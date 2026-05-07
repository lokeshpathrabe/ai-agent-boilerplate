# Plan: Language-Agent System

## TL;DR

Build a full-stack language improvement platform (FastAPI backend + React frontend) with:

- **Multi-personality coaches** (3 initial: IELTS, Public Speaking, Professional Communication)
- **Pluggable LLM adapters** for seamless model switching (OpenAI → Anthropic → Groq)
- **Multi-aspect language evaluation** (grammar, vocabulary, fluency, pronunciation) with real-time + on-demand feedback
- **LangChain + Phoenix observability** for tracing and performance monitoring
- **MongoDB history** for conversation persistence and learning analytics
- **Adapter patterns** for LLM providers and custom evaluators for extensibility

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Frontend (React + TS)                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ Coach Selection │ Chat UI │ Real-time Scoring │ History  │   │
│  └──────────────────────────────────────────────────────────┘   │
└──────────────────────────┬──────────────────────────────────────┘
                           │ REST API / WebSocket
┌──────────────────────────▼──────────────────────────────────────┐
│                      Backend (FastAPI + Python)                  │
│  ┌────────────────────────────────────────────────────────┐     │
│  │ Coach System (Adapter)                                 │     │
│  │  ├─ IELTS Coach                                        │     │
│  │  ├─ Public Speaking Coach                             │     │
│  │  └─ Professional Communication Coach                  │     │
│  └────────────────────────────────────────────────────────┘     │
│  ┌────────────────────────────────────────────────────────┐     │
│  │ Evaluation Engine (Adapter Pattern)                    │     │
│  │  ├─ Grammar Evaluator                                 │     │
│  │  ├─ Vocabulary Evaluator                              │     │
│  │  ├─ Fluency Evaluator                                 │     │
│  │  └─ Pronunciation Evaluator                           │     │
│  └────────────────────────────────────────────────────────┘     │
│  ┌────────────────────────────────────────────────────────┐     │
│  │ LLM Factory (Provider Adapter)                         │     │
│  │  ├─ OpenAI (default)                                  │     │
│  │  ├─ Anthropic                                         │     │
│  │  └─ Groq                                              │     │
│  └────────────────────────────────────────────────────────┘     │
│  ┌────────────────────────────────────────────────────────┐     │
│  │ LangChain + Phoenix (OpenInference) Tracing Layer      │     │
│  └────────────────────────────────────────────────────────┘     │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│              Data Layer (MongoDB + Environment)                  │
│  ├─ Conversation History (sessions + messages)                  │
│  ├─ Evaluation Scores (per message, per aspect)                 │
│  ├─ User Profiles (coach preferences, skill levels)             │
│  └─ Phoenix Project (observability + traces)                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Implementation Steps

### Phase 1: Project Foundation & Setup

1. **Initialize project structure**
   - Backend: `mkdir -p language-agent/{backend,frontend}`
   - Python structure: `backend/src/{app,langchain_app,tests}`
   - React structure: `frontend/{src,public,scripts}`
   - Configuration: `.env.example`, `pyproject.toml`, `package.json`

2. **Setup Backend Dependencies**
   - FastAPI, Uvicorn, Pydantic
   - LangChain core + partners (langchain, langchain-openai, langchain-anthropic, langchain-groq)
   - Arize Phoenix (`arize-phoenix-otel`) + OpenInference instrumentors
   - Motor (async MongoDB driver)
   - Python-jose for JWT, bcrypt for password hashing
   - Create `requirements.txt` and `requirements-dev.txt`

3. **Configure Environment & Infrastructure**
   - Create `.env` template with: OPENAI_API_KEY, ANTHROPIC_API_KEY, GROQ_API_KEY, MONGODB_URI, PHOENIX_COLLECTOR_ENDPOINT, PHOENIX_PROJECT_NAME
   - Setup local Docker Compose for MongoDB + Phoenix tracing UI/collector
   - Configure backend logging (structlog for Python)

### Phase 2: Backend Core Architecture (_parallel with Phase 1_)

5. **Implement LLM Factory (Adapter Pattern)**
   - File: `backend/src/agent/llm_factory.py`
   - Create `BaseLLMProvider` interface (abstract base)
   - Implement: `AnthropicProvider`
   - Each provider encapsulates initialization, token counting, cost tracking
   - Factory methods: `create_llm(provider_name, model, **kwargs)`, `list_available_models(provider)`
   - Store provider configs in Pydantic settings with hot-reloading capability

6. **Implement Coach System (Strategy/Adapter Pattern)**
   - File: `backend/src/langchain_app/coaches/base_coach.py`
   - Create `BaseCoach` abstract class with:
     - `name`, `description`, `system_prompt` properties
     - `get_system_message()` method
     - `create_conversation_chain()` method returning LangChain Runnable
     - `get_evaluation_focus()` returning list of aspects to evaluate
   - Concrete implementations:
     - File: `backend/src/langchain_app/coaches/ielts_coach.py` (focus: formal English, IELTS exam patterns)
     - File: `backend/src/langchain_app/coaches/public_speaking_coach.py` (focus: clarity, pace, engagement)
     - File: `backend/src/langchain_app/coaches/professional_coach.py` (focus: business communication, tone)
   - Coach Registry: `backend/src/langchain_app/coaches/registry.py` (factory for coach instantiation)

7. **Implement Evaluation Engine (Adapter Pattern)**
   - File: `backend/src/langchain_app/evaluators/base_evaluator.py`
   - Create `BaseEvaluator` abstract class with:
     - `name`, `aspect` (grammar/vocabulary/fluency/pronunciation)
     - `evaluate(user_input, context) -> EvaluationResult` (Pydantic model with score 0-10, feedback, suggestions)
     - `requires_reference: bool` and `requires_context: bool`
   - Concrete implementations:
     - File: `backend/src/langchain_app/evaluators/grammar_evaluator.py` (LLM-based + pattern matching)
     - File: `backend/src/langchain_app/evaluators/vocabulary_evaluator.py` (diversity scoring, idiomatic usage)
     - File: `backend/src/langchain_app/evaluators/fluency_evaluator.py` (coherence, sentence structure)
     - File: `backend/src/langchain_app/evaluators/pronunciation_evaluator.py` (audio analysis with external API or mock)
   - Evaluator Registry: `backend/src/langchain_app/evaluators/registry.py`
   - Batch evaluator for running all evals in parallel

8. **Setup Phoenix Observability**
   - File: `backend/src/app/tracing.py`
   - Initialize Phoenix OTel tracer via `phoenix.otel.register(project_name=..., endpoint=...)`
   - Auto-instrument LangChain (`openinference-instrumentation-langchain`) and FastAPI (`opentelemetry-instrumentation-fastapi`)
   - Attach span attributes for user_id, session_id, coach_type at request boundaries
   - Surface token-usage metrics from OpenInference span attributes

9. **Implement MongoDB Schema & DAOs**
   - File: `backend/src/langchain_app/db/schemas.py` (Pydantic models for DB)
     - `User` (id, email, password, coach_preference, skill_level, created_at)
     - `Conversation` (id, user_id, coach_type, created_at, updated_at, messages_count)
     - `Message` (id, conversation_id, role, content, created_at)
     - `Evaluation` (id, message_id, aspect, score, feedback, suggestions, created_at)
   - File: `backend/src/langchain_app/db/dao.py` (data access objects using Motor)
     - `ConversationDAO` (create, get_by_id, list_user_conversations, update)
     - `MessageDAO` (create, get_by_conversation, bulk_insert)
     - `EvaluationDAO` (create, get_by_message, get_stats_for_user)
     - `UserDAO` (create, get_by_email, update_preferences)
   - Create indexes for common queries: `{user_id, created_at}`, `{conversation_id}`, `{message_id}`

### Phase 3: Backend API & Business Logic (_depends on Phase 2 steps 5-9_)

10. **Implement FastAPI Routes & Endpoints**
    - File: `backend/src/app/routes/auth.py`
      - `POST /auth/register` (email, password)
      - `POST /auth/login` (email, password → JWT token)
    - File: `backend/src/app/routes/coach.py`
      - `GET /coaches` (list available coaches with descriptions)
      - `POST /coaches/{coach_name}/preference` (set user's preferred coach)
    - File: `backend/src/app/routes/chat.py`
      - `POST /chat/{user_id}/message` (send message, get immediate response + async evals)
      - `GET /chat/{user_id}/history` (paginated conversation history)
      - `GET /chat/{user_id}/conversation/{conversation_id}` (full conversation with evaluations)
    - File: `backend/src/app/routes/evaluations.py`
      - `GET /evaluations/{message_id}` (get all eval results for message)
      - `GET /stats/{user_id}` (aggregated progress: trends, strengths, weaknesses)
    - Use Postman to validate initial backend response shape and outputs before frontend integration

11. **Implement Chat Logic with LangChain Chains**
    - File: `backend/src/langchain_app/chains/chat_chain.py`
    - Create reusable chain factory:
      ```
      coach_instance.create_conversation_chain()
      → prompt + LLM + output parser
      → RunnableWithMessageHistory (MongoDB-backed)
      ```
    - Phoenix's LangChainInstrumentor auto-traces every chain run; add custom span attributes (user_id, coach_type) at request entry
    - Handle async invocation for non-blocking I/O
    - Implement token-aware response truncation

12. **Implement Real-Time Evaluation System**
    - File: `backend/src/langchain_app/evaluation_pipeline.py`
    - Two evaluation flows:
      - **On-demand** (POST /chat/{user_id}/message): Wait for all evaluators async, return scores in response
      - **Real-time** (WebSocket): Stream typing analysis (debounced every 500ms) with preliminary scores
    - Create evaluation orchestrator:
      - Concurrently run all aspect evaluators using asyncio.gather()
      - Cache reference context for multi-pass evaluation
      - Return `EvaluationResult[]` per user message

### Phase 5: Frontend Application (_after Phase 3 completes_)

13. **Setup React Project & Component Structure**
    - Initialize Vite-based React + TypeScript project
    - Install frontend dependencies: React 18, TypeScript, Vite, TanStack Query, Zustand/Redux, Axios, Tailwind CSS, Shadcn/ui, WebSocket client library, Recharts
    - Structure: `frontend/src/{components,pages,hooks,services,store,utils}`
    - Components:
      - `CoachSelector.tsx` (card-based coach selection, store choice in Zustand)
      - `ChatInterface.tsx` (main chat UI with message bubbles)
      - `EvaluationPanel.tsx` (display language scores breakdown)
      - `HistoryPanel.tsx` (sidebar with conversation list and search)
      - `ProgressDashboard.tsx` (charts for language improvement over time)
      - `UserSettings.tsx` (coach preference, skill level)

14. **Implement API Client & State Management**
    - File: `frontend/src/services/api.ts` (Axios client with auth interceptor)
      - Auth endpoints (register, login, logout)
      - Chat endpoints (send message, fetch history)
      - Coach endpoints (list coaches)
      - Evaluation endpoints (fetch stats)
    - File: `frontend/src/store/useAuthStore.ts` (Zustand for auth state)
      - Store JWT token, user info, login/logout actions
    - File: `frontend/src/store/useChatStore.ts` (Zustand for chat state)
      - Store current conversation, messages, coach selection
    - File: `frontend/src/hooks/useChat.ts` (custom hook for chat logic)
      - Send message, handle streaming responses, retry logic

15. **Implement WebSocket for Real-Time Feedback**
    - File: `frontend/src/services/websocket.ts`
    - Connect to `/ws/chat/{user_id}?coach={coach_name}`
    - Listen for real-time evaluation events
    - Display preliminary scores as user types
    - Graceful reconnection with exponential backoff

16. **Build Chat & Evaluation UI**
    - `ChatInterface`: Message list, input field, coach context header
    - `EvaluationPanel`: Grid display of 4 language aspects (grammar, vocabulary, fluency, pronunciation)
      - Each aspect shows: score (0-10), feedback text, suggestions
      - Color coding: red (poor), yellow (fair), green (excellent)
    - Typing indicator and loading states
    - Error handling & retry UI

---

## Detailed Design Decisions

### Database Schema (MongoDB)

```javascript
// Collections
db.users
  _id: ObjectId
  email: string (unique index)
  password_hash: string
  coach_preference: string (default: "ielts")
  skill_level: string ("beginner" | "intermediate" | "advanced")
  created_at: ISODate
  updated_at: ISODate

db.conversations
  _id: ObjectId
  user_id: ObjectId (index)
  coach_type: string
  created_at: ISODate (TTL index: 30 days auto-delete)
  updated_at: ISODate
  message_count: number
  summary: string (auto-generated after N messages)

db.messages
  _id: ObjectId
  conversation_id: ObjectId (index)
  role: string ("user" | "assistant")
  content: string
  created_at: ISODate
  tokens_used: number

db.evaluations
  _id: ObjectId
  message_id: ObjectId (index)
  aspect: string ("grammar" | "vocabulary" | "fluency" | "pronunciation")
  score: number (0-10)
  feedback: string
  suggestions: [string]
  confidence: number (0-1)
  created_at: ISODate

Phoenix project (separate service; not stored in MongoDB)
  Stores full LangChain run traces via OTLP for debugging & analytics
```

### Adapter Pattern Implementation

**LLM Adapter:**

```python
# Base class
class LLMProvider(ABC):
    @abstractmethod
    def create_llm(self, model: str, **kwargs) -> BaseChatModel: ...

    @abstractmethod
    def list_models(self) -> List[str]: ...

    @abstractmethod
    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float: ...

# Factory
class LLMFactory:
    _providers = {
        "openai": OpenAIProvider(),
        "anthropic": AnthropicProvider(),
        "groq": GroqProvider(),
    }

    @classmethod
    def create(cls, provider: str, model: str, **kwargs):
        return cls._providers[provider].create_llm(model, **kwargs)
```

**Coach Adapter:**

```python
class BaseCoach(ABC):
    @abstractmethod
    def get_system_message(self) -> str: ...

    @abstractmethod
    def get_evaluation_focus(self) -> List[str]: ...

    def create_conversation_chain(self, llm) -> Runnable:
        # Template implementation for all coaches
        prompt = ChatPromptTemplate.from_messages([...])
        return prompt | llm | StrOutputParser()

# Concrete coaches add specialized system prompts & evaluation focuses
```

**Evaluator Adapter:**

```python
class BaseEvaluator(ABC):
    @abstractmethod
    async def evaluate(self, text: str, context: str) -> EvaluationResult: ...

    @property
    @abstractmethod
    def aspect(self) -> str: ...

# Concrete evaluators implement language-specific logic
# All wrapped in concurrent executor for parallel evaluation
```

### Real-Time vs. On-Demand Feedback

- **On-demand (HTTP POST)**: Full evaluation suite runs, returns all scores
- **Real-time (WebSocket)**:
  - Preliminary scores on every keystroke (debounced 500ms)
  - Lightweight: only fast evaluators (pattern-based)
  - Final scores computed after message submission
  - Stream updates to client continuously

---

## Relevant Files to Create

### Backend

- `backend/src/app/main.py` — FastAPI app init
- `backend/src/app/config.py` — Settings (Pydantic + environment)
- `backend/src/app/dependencies.py` — Dependency injection
- `backend/src/app/middleware/auth.py` — JWT verification
- `backend/src/app/routes/{auth,coach,chat,evaluations}.py`
- `backend/src/langchain_app/llm_factory.py` — LLM provider adapter
- `backend/src/langchain_app/coaches/{base_coach,ielts_coach,public_speaking_coach,professional_coach,registry}.py`
- `backend/src/langchain_app/evaluators/{base_evaluator,grammar_evaluator,vocabulary_evaluator,fluency_evaluator,pronunciation_evaluator,registry}.py`
- `backend/src/langchain_app/chains/chat_chain.py`
- `backend/src/langchain_app/evaluation_pipeline.py`
- `backend/src/langchain_app/db/{schemas,dao}.py`
- `backend/src/app/tracing.py` (Phoenix OTel setup + LangChain/FastAPI instrumentation)
- `backend/pyproject.toml` or `requirements.txt`

### Frontend

- `frontend/src/components/{CoachSelector,ChatInterface,EvaluationPanel,HistoryPanel,ProgressDashboard,UserSettings}.tsx`
- `frontend/src/pages/{Login,Register,Dashboard,Chat,Settings}.tsx`
- `frontend/src/services/{api,websocket}.ts`
- `frontend/src/store/{useAuthStore,useChatStore}.ts`
- `frontend/src/hooks/useChat.ts`
- `frontend/src/App.tsx` — Routing + layout
- `frontend/package.json`, `vite.config.ts`, `tsconfig.json`

### Config & Deployment

- `.env.example` — Environment template
- `docker-compose.yml` — Local MongoDB
- `.gitignore` — Standard exclusions
- `README.md` — Setup & run instructions

---

## Implementation Phases & Dependencies

```
Phase 1: Foundation
  ├─ Project structure & dependencies ← START HERE
  └─ Environment configuration

Phase 2: Backend Architecture (can start ~parallel with Phase 1 steps)
  ├─ LLM Factory (step 5)
  ├─ Coach System (step 6) ← depends on step 5
  ├─ Evaluation Engine (step 7) ← depends on step 5
  ├─ Phoenix Tracing Setup (step 8) ← independent
  └─ MongoDB & DAOs (step 9) ← independent

Phase 3: Backend API (depends on Phase 2 complete)
  ├─ FastAPI Routes (step 10) ← depends on step 9
  ├─ Chat Logic (step 11) ← depends on steps 5, 6, 8
  └─ Real-Time Evaluation (step 12) ← depends on steps 7, 11

Phase 5: Frontend (after Phase 3 completes)
  ├─ Project setup (step 13) ← independent
  ├─ API Client (step 14) ← depends on Phase 3 step 10
  ├─ WebSocket (step 15) ← depends on Phase 3 step 12
  └─ UI Components (step 16) ← depends on steps 13, 14
```

**Critical Path**: 1 → 2 (steps 5-9) → 3 (steps 10-12) → 5 (step 16)
**Time Estimate** (2 engineers):

- Phase 1: 1 day
- Phase 2: 4-5 days
- Phase 3: 3-4 days
- Phase 4: 4-5 days
- Total: 2-3 weeks

---

## Verification Steps

### Backend Unit Tests

1. LLM Factory: Mock LLM providers, verify switching works
2. Coach System: Test each coach's system prompt & evaluation focus
3. Evaluators: Test each evaluator on sample text, check score ranges
4. MongoDB DAOs: In-memory Mongomock or local container
5. Integration: Full chain (chat → LLM → evaluation) with mocked APIs

### Backend Integration Tests

1. Full API endpoints with test client (FastAPI TestClient)
2. Phoenix tracing: Verify traces appear in the Phoenix UI (http://localhost:6006)
3. End-to-end chat flow with all evaluators
4. Use Postman to validate initial API outputs and response contracts before frontend work begins

### Frontend Tests

1. Component tests: Coach selector, chat input, evaluation display
2. State management: Auth store, chat store updates
3. API integration: Mock fetch calls, verify payloads
4. WebSocket: Mock WebSocket, verify event handling

### Manual E2E Testing

1. Sign up → Set coach preference → Send message → See evaluations
2. Real-time feedback: Type slowly, see preliminary scores update
3. History: Verify past conversations persist in sidebar
4. Switch providers: Change LLM provider in .env, verify responses differ
5. Phoenix dashboard: Open project, see full trace of conversation

---

## Extensibility Notes (Future)

- **New Coach**: Subclass `BaseCoach`, add to registry
- **New Evaluator**: Subclass `BaseEvaluator`, add to registry
- **New LLM**: Subclass `LLMProvider`, add to factory
- **Audio Support**: Implement pronunciation evaluator with Hugging Face Speech-to-Text
- **Multi-language**: Add language selection to user profile, coach system prompts
- **Export Reports**: PDF export of improvement progress
