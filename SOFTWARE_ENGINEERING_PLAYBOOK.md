# A reusable software engineering playbook

This is a standalone guide for designing, implementing, testing, and operating software. It can be passed to a developer or coding assistant with any new or existing project. No access to the repository it originated from is required.

The principles apply to backend services, CLIs, desktop applications, and background workers. Python and an expense approval application are illustrative examples; translate the ideas into the target language and framework. Web APIs, databases, caches, and queues are optional choices, not required components of every project.

**How to use this guide:** sections 1–19 contain portable guidance. Start with responsibilities and boundaries, work through the expense example, then apply the testing and delivery checklist. Appendix A contains an optional case study from an arXiv application. Its filenames are examples, never paths assumed to exist in your project.

### Instructions for a developer or LLM receiving this file

1. Establish the target project's purpose, users, requirements, language, runtime, and constraints. For an existing project, inspect its actual files, conventions, tests, and build commands before proposing changes.
2. Map responsibilities to the project's real modules. Do not assume any example path, class, dependency, service, or command in this guide already exists.
3. Prefer the smallest design that satisfies the requirements. Preserve useful existing conventions; justify a new abstraction or restructuring by a concrete problem.
4. Before implementation, state the intended behavior, important failure cases, affected boundaries, and suitable validation. Ask only for missing decisions that materially affect the result.
5. Implement in reviewable increments. Test the observable behavior, exercise real adapters where necessary, and report the commands actually run and their outcomes.
6. Distinguish recommendations from implemented features, fake-based tests from real integration evidence, and measured results from assumptions. Mark checks that could not run.
7. Treat the appendix as optional illustration. Do not copy its domain, infrastructure, limitations, or repository-specific paths into an unrelated project.

## 1. What good organization is trying to accomplish

Software changes constantly. A useful design makes the likely changes understandable and contained.

Suppose an expense app changes its approval policy, database, email provider, or HTTP framework. These are four different reasons to change code. Putting all four inside one endpoint makes each change affect unrelated behavior and makes testing expensive.

The goal is **high cohesion** and **low coupling**. Cohesion means a module's contents serve a clear purpose. Coupling means how much one module knows about another. A database adapter should understand database queries; an approval rule should understand approval conditions. The approval rule should not need an HTTP request object or an email API key.

Ask these questions when splitting code:

- What responsibility does this module own?
- What does it receive and return?
- What can fail, and how is that failure represented?
- What does it own and therefore need to close or clean up?
- Can I change or test it without starting the whole application?

A small module with an unclear responsibility is still unclear. A long but cohesive algorithm does not automatically need to be split into ten wrappers.

## 2. The responsibilities behind the folders

| Responsibility | What it owns | Example module names (illustrative) |
| --- | --- | --- |
| Entry-point / transport adapter | Parse a request, command, or UI action; call a use case; present its result | `api.py`, `cli.py`, `controllers/` |
| Input/output contract | Validate external input and define public result shapes | `schemas.py`, `contracts/` |
| Application use case | Coordinate a user action, domain rules, and dependencies | `service.py`, `use_cases/` |
| Domain logic | Business rules, entities, allowed transitions, calculations | `domain.py`, `rules.py` |
| Persistence model | Stored fields, relationships, and database constraints | `models.py`, `persistence/models/` |
| Repository adapter | Implement the storage operations a use case requires | `repository.py`, `adapters/storage/` |
| External-service adapter | Translate application operations into vendor calls | `email_client.py`, `adapters/payments/` |
| Composition root | Construct dependencies and wire the application | `bootstrap.py`, `app.py` |
| Configuration | Load and validate settings | `config.py`, `settings.py` |
| Lifecycle | Acquire resources and close them on shutdown or failed startup | Application lifecycle function |
| Operational entry points | Start, test, migrate, diagnose, or package | `scripts/`, task runner, build configuration |

These are responsibilities, not a mandate for eleven directories. A small program can keep several in one file. Split them when they have different reasons to change or need independent testing. Shared business workflows should live outside HTTP or UI adapters so another entry point can reuse them without importing presentation code.

A useful target is:

```mermaid
flowchart LR
    HTTP[HTTP adapter] --> USECASE[Application use case]
    CLI[CLI adapter] --> USECASE
    JOB[Background job adapter] --> USECASE
    USECASE --> RULES[Domain rules and data]
    USECASE --> PORTS[Small dependency interfaces]
    DB[Database implementation] -. implements .-> PORTS
    EXT[External API implementation] -. implements .-> PORTS
    WIRE[Startup / composition root] --> USECASE
    WIRE --> DB
    WIRE --> EXT
```

The arrows describe code dependencies and construction, not a requirement to deploy separate services. All of these modules can run in one process.

## 3. Start with less structure; grow it when there is a reason

For a small app, this is enough:

```text
project/
├── src/
│   ├── main.py          # App construction and lifecycle
│   ├── config.py
│   ├── api.py           # HTTP handling
│   ├── schemas.py       # Transport contracts
│   ├── approvals.py     # Rules and approval use case
│   └── persistence.py   # Database operations
├── tests/
│   ├── test_approvals.py
│   └── test_api.py
├── pyproject.toml
├── .env.example
└── README.md
```

When approval, reporting, and reimbursements become substantial features, group by feature:

```text
src/
├── app.py
├── config.py
├── approvals/
│   ├── domain.py        # Rules, entities, domain errors
│   ├── service.py       # Approval use cases
│   ├── ports.py         # Interfaces the use cases require
│   ├── repository.py    # Concrete persistence implementation
│   ├── api.py
│   └── schemas.py
├── reimbursements/
│   └── ...
└── infrastructure/
    ├── database.py
    └── email_client.py
```

A technical-layer layout with `routes/`, `services/`, and `repositories/` also works. Feature grouping helps when one change otherwise requires jumping between many large directories. Pick the layout that makes actual changes easy to follow.

Do not pre-create empty `managers`, `handlers`, `strategies`, and `factories` for every feature. Add a boundary when it owns an independent responsibility, isolates a volatile dependency, or makes an important behavior testable.

### How to decide where a new file belongs

Start with what changes, not a favorite directory name. A new approval rule belongs with approval domain logic; a new payment provider belongs behind a payment adapter; a new HTTP endpoint belongs in the transport layer and calls an existing or new use case.

- **Keep related behavior together.** Split a file when it has distinct responsibilities or changes for unrelated reasons, not because it crosses an arbitrary line count.
- **Group tests around behavior and boundaries.** Small projects can use a flat test directory. Larger projects can separate `unit/`, `integration/`, and `e2e/`, then group by feature. Test names should describe the promised behavior rather than mirror every private helper.
- **Keep shared code specific.** Extract a shared module when multiple consumers need the same policy or contract. Prefer `money.py` or `pagination.py` over an expanding `utils.py`. Similar-looking code need not share an abstraction if it changes for different reasons.
- **Keep imports directional.** Core rules should not import UI routes or provider SDKs. If two features import each other, reconsider ownership or introduce a small shared contract instead of hiding the cycle with delayed imports.
- **Keep public module interfaces small.** Expose what callers need; keep internal helpers internal. Do not let every feature reach into another feature's persistence details.
- **Separate source from generated artifacts.** Build output, temporary files, reports, caches, local secrets, and downloaded data need deliberate locations and ignore rules. Check in reproducible fixtures when appropriate, not accidental runtime state.
- **Make the root navigable.** Put build/dependency configuration and a short README at the root. Add `docs/`, migration directories, and scripts only when they contain useful material. Use the language's packaging conventions; the example Python tree is not a universal packaging recipe.

For example, adding reimbursement notifications might require a notification interface, an email adapter, use-case wiring, and failure tests. It does not automatically require a new service deployment, a queue, or one class per file.

## 4. Functions, classes, types, and naming

**Use a function for a transformation or rule with explicit inputs and output.** Calculating a total, validating a transition, and normalizing a value are examples. They do not need a database or an object lifecycle.

**Use a class when an object owns dependencies, state, or lifecycle.** An `EmailClient` owns an HTTP client; an `ApprovalService` coordinates collaborators; an `ExpenseRepository` operates through a database session. Those are reasonable reasons for classes.

A class with one static method and no state may add little. A class with twenty unrelated responsibilities may need to be split. A function that accepts fifteen dependencies probably needs a more coherent boundary, not merely a constructor around the same complexity.

Use type annotations to make contracts visible. A dataclass is useful for internal data; an API validation model is useful at an untrusted input boundary; an ORM model describes persistence. These roles can overlap in a tiny app, but separating them becomes valuable when their fields, validation, or lifetimes differ.

Type annotations alone do not validate arbitrary runtime input. Also avoid declaring a complicated response as `dict[str, Any]` when a small named type would catch missing fields. For example, a named payment result can express pending, captured, and failed outcomes more reliably than an unstructured dictionary.

Name things after their purpose: `approve_expense`, `find_by_customer`, `send_receipt`, `ApprovalConflict`. Names such as `process_data`, `handle_stuff`, and `Manager` conceal the responsibility. Comments should explain constraints and decisions—why a call must retain its concurrency slot, for example—rather than restating `count += 1`.

### Familiar principles expressed as decisions

| Principle | A useful decision | A misuse to avoid |
| --- | --- | --- |
| Single responsibility | Keep approval policy separate from HTTP parsing and SQL details | Interpreting it as one function per file |
| Dependency inversion | Let a use case depend on the repository behavior it requires | Making the core depend on a web router or a particular vendor response |
| Interface segregation | Define a small approval repository interface | Forcing every implementation to expose a generic twenty-method CRUD interface |
| Substitutability | A real repository and a fake honor the same observable contract | A fake that always succeeds while the real operation can conflict |
| Open/closed principle | Add another adapter without rewriting the approval rule | Creating an extension framework before there is a real variation |
| DRY | Keep one definition of an important policy; share JSON/SSE workflow behavior | Combining superficially similar code with different reasons to change |
| KISS | Choose a design people can follow and operate | Calling hidden failure handling “simple” because the code is short |
| YAGNI | Add abstraction or infrastructure when a requirement justifies it | Omitting integrity checks for failures already possible today |

SOLID is a vocabulary for reviewing tradeoffs, not a certificate a repository earns by using classes. When HTTP, CLI, and background jobs perform the same business action, share the application use case while keeping their presentation and error mapping separate.

## 5. Design patterns: when they help

| Pattern or technique | What it means | When it helps / limitation |
| --- | --- | --- |
| Dependency injection | Supply dependencies rather than construct them inside operations | Separates wiring from behavior and enables controlled tests |
| Factory function | Centralize object construction and configuration | Useful when construction is repeated or complex; does not require an Abstract Factory hierarchy |
| Adapter | Translate a vendor interface into application operations | Isolates provider details and error translation |
| Repository | Expose storage operations meaningful to the caller | Keep transaction ownership explicit; avoid an unused generic CRUD hierarchy |
| Composition | Assemble behavior from collaborators | Prefer small collaborators over deep inheritance chains |
| Context manager / resource scope | Tie acquisition and cleanup to a lifetime | Files, sessions, connections, locks, and transactions |
| Functional core with I/O boundary | Separate deterministic rules from external work | Makes rules cheap to test and effects easier to inspect |
| State machine | Make states and allowed transitions explicit | Approval, fulfillment, or reconciliation with branching lifecycles |
| Strategy | Select between interchangeable behaviors with one contract | Use a function or small interface before introducing a class hierarchy |
| Instrumentation | Observe operations without embedding vendor details in rules | Logs, metrics, and traces should follow meaningful boundaries |
| Process-local caching | Reuse values or construction within a process | Does not create a shared singleton across worker processes |

Use interfaces where they earn their cost: interchangeable providers, a meaningful test boundary, or a dependency you want the application to control. A Python `Protocol` can express the operations a caller needs without forcing every implementation into an inheritance hierarchy.

## 6. Worked example: expense approval

This example is a **teaching design**, not a required framework or complete application. It shows an expense approval use case that can be called by HTTP, a CLI, or a job. Currency uses integer cents. The sample policy requires a permitted approver who did not submit the expense and whose limit covers the amount. Real systems may need tenant, currency, delegation, and additional authorization rules.

The transport obtains `Approver` from trusted authentication/authorization code. It must not accept a user's self-declared approval limit from a request body.

```python
from dataclasses import dataclass, replace
from typing import Literal, Protocol


class Forbidden(Exception):
    pass


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


@dataclass(frozen=True)
class Expense:
    id: str
    submitter_id: str
    amount_cents: int
    status: Literal["pending", "approved"] = "pending"
    version: int = 0


@dataclass(frozen=True)
class Approver:
    user_id: str
    limit_cents: int


def approved_expense(expense: Expense, actor: Approver) -> Expense:
    if expense.amount_cents <= 0:
        raise ValueError("Expense amount must be positive")
    if actor.user_id == expense.submitter_id:
        raise Forbidden("You cannot approve your own expense")
    if expense.amount_cents > actor.limit_cents:
        raise Forbidden("Expense exceeds approval authority")
    if expense.status == "approved":
        return expense
    if expense.status != "pending":
        raise Conflict("Expense cannot transition to approved")
    return replace(expense, status="approved", version=expense.version + 1)


class ExpenseRepository(Protocol):
    def get(self, expense_id: str) -> Expense | None: ...

    def save_if_version(self, expense: Expense, expected_version: int) -> bool:
        """Atomically save only if the stored version still matches."""
        ...


class ApprovalService:
    def __init__(self, expenses: ExpenseRepository):
        self.expenses = expenses

    def approve(self, expense_id: str, actor: Approver) -> Expense:
        current = self.expenses.get(expense_id)
        if current is None:
            raise NotFound("Expense does not exist")
        updated = approved_expense(current, actor)
        if updated == current:
            return current
        if not self.expenses.save_if_version(updated, current.version):
            raise Conflict("Expense changed; reload before approving")
        return updated
```

Notice the boundaries. The rule does not import HTTP or SQL. The service coordinates retrieval and saving. The protocol describes a behavior the service needs. A concrete database repository must implement the conditional write atomically; a read followed by an unconditional write would violate that contract.

Repeated approval by an authorized actor returns the already approved record without another write. Concurrent approval is different: two callers can read the same version, so the database must detect the race. If approval also inserts an audit row, the state transition and audit write should share one transaction.

Here is a small fake and two example tests:

```python
class MemoryExpenses:
    def __init__(self, expense: Expense):
        self.items = {expense.id: expense}
        self.writes = 0

    def get(self, expense_id: str) -> Expense | None:
        return self.items.get(expense_id)

    def save_if_version(self, expense: Expense, expected_version: int) -> bool:
        current = self.items.get(expense.id)
        if current is None or current.version != expected_version:
            return False
        self.items[expense.id] = expense
        self.writes += 1
        return True


def test_approval_is_repeatable_without_duplicate_writes():
    repo = MemoryExpenses(Expense("e1", "submitter", 5000))
    service = ApprovalService(repo)
    actor = Approver("reviewer", 10000)
    first = service.approve("e1", actor)
    second = service.approve("e1", actor)
    assert first.status == "approved"
    assert first == second
    assert repo.writes == 1


def test_submitter_cannot_approve_own_expense():
    expense = Expense("e1", "submitter", 5000)
    try:
        approved_expense(expense, Approver("submitter", 10000))
    except Forbidden:
        return
    raise AssertionError("Expected self-approval to be rejected")
```

The fake makes unit tests fast. It does not establish real database transaction behavior or thread safety. An integration test must verify that two independent sessions racing on one version cannot both update it.

An HTTP adapter would authenticate the caller, validate the expense ID, call `service.approve()`, serialize a response, and map known errors to the public contract. Keep transport validation separate from authorization and business rules. This example uses synchronous persistence; run it in a suitable synchronous handler/thread boundary, or use an async persistence implementation if the application's request model requires it.

## 7. Dependency injection and application lifecycle

Entry points receive dependencies constructed by the application. In tests, supply controlled replacements without changing the use case's behavior. The general technique works with or without a DI framework: passing a repository into `ApprovalService(repo)` is already dependency injection.

Decide dependency scope deliberately:

| Scope | Suitable examples | Avoid sharing |
| --- | --- | --- |
| Application / worker | Configuration, connection pools, reusable HTTP clients | Mutable state for one user's request |
| Request / use case | Database session, current actor, trace context, request options | Across unrelated requests |
| Operation | Transaction, temporary file, acquired concurrency permit | Beyond its documented lifetime |

A shared pool is different from a shared session. A pool manages reusable connections; a database session represents mutable unit-of-work state. SQLAlchemy documents a session per thread or async session per task, rather than concurrently sharing one session. See [Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html).

Application startup should construct required dependencies and establish readiness; shutdown should close resources the application owns. Cleanup placed only after a bare `yield` may be skipped on failure, and partial startup can leave already-created resources open.

A stronger alternative is to register cleanup immediately as each resource is created, using `try/finally` or an exit stack. The following is a schematic design; its constructors/cleanup methods must be adapted to the actual libraries:

```text
enter application lifecycle
  open database; immediately register database cleanup
  open HTTP client; immediately register client cleanup
  construct use cases from those dependencies
  start serving
on normal shutdown or startup failure
  run all registered cleanup in reverse order
```

Python's [AsyncExitStack](https://docs.python.org/3.12/library/contextlib.html#contextlib.AsyncExitStack) supports composing cleanup for partially initialized async applications. Put object construction in a small composition root; keep expensive connections and service startup out of module import paths.

## 8. Configuration, contracts, and typed outcomes

Central settings are preferable to scattered `os.getenv()` calls throughout business logic. Validate required settings at startup and give actionable errors. Keep checked-in defaults/templates separate from local secrets; initialization scripts should preserve existing credentials when services already have persistent data.

Avoid printing connection strings, tokens, full provider exceptions, or expanded secret-bearing configuration. Use the deployment environment's secret mechanism and access controls. Local development defaults such as exposed database ports, disabled authentication, and development passwords are not a production security template.

Use explicit contracts for ordinary outcomes as well as failures. For example, distinguish an accepted booking from a waitlisted booking or a pending payment from a captured payment.

Do not return the same empty value for every situation:

```text
[] because nothing matched
[] because the database timed out
[] because validation failed
```

Those have different meanings. Return a successful empty result for “no matches”; represent infrastructure or validation failure separately. For operations with several successful states, a typed result with named states is often clearer than a collection of unrelated booleans that can contradict each other.

Contracts should also preserve user intent. For example, “approve this”, “delete the current item”, or “book that slot” requires an explicit target and authorization context. Plausible output does not establish that the intended object was selected.

Document how contracts evolve. Adding an optional response field can be compatible; renaming a required field or changing a streaming event's meaning can break clients. Test important consumers against the contract, use a deliberate versioning/deprecation policy where necessary, and make pagination order stable when clients must traverse changing data.

### Cache correctness is part of the contract

The governing rule is: two operations may share a cached result only when the inputs that determine the result are equivalent.

A key may need the tenant, authorization scope, locale, filter/sort options, and a data or policy version. A cache keyed only by a path can expose one user's private result to another. Authorization must still be enforced on cache hits.

Choose a freshness policy: time-to-live, invalidation after writes, versioned keys, or a combination. A TTL limits how long a value survives; it does not establish correctness after a write. A revision lookup on every request can itself become a dependency and a performance cost. Measure that tradeoff rather than assuming cache hits are free.

Store completed valid results, distinguish a genuine negative result from a dependency failure, and decide whether negative results should be cached at all. If simultaneous misses can overload a dependency, consider bounded request coalescing and expiry jitter. These are optional additions for a demonstrated workload, not requirements for every cache.

Stable content IDs and hashes are useful for reproducibility, deduplication, and detecting changes. They do not authorize access or establish that the underlying content is trustworthy.

## 9. Transactions, consistency, and repeatable operations

Use a resource scope that rolls back on exceptions and always closes the session. If every repository method commits internally, a use case spanning several calls becomes harder to make atomic.

For related writes, let the use case or unit-of-work boundary own the transaction. Repositories can add/update/flush records without independently committing every step. SQLAlchemy's [transaction context](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) provides commit/rollback scope. Avoid wrapping methods that already commit and assuming the outer block can undo an earlier committed change.

Other transferable consistency rules:

- Enforce uniqueness and critical invariants in the database as well as checking them in application code. “Check, then insert” can race.
- Use conditional version updates or appropriate locks when concurrent edits must be detected.
- Use explicit migrations for schema evolution. `metadata.create_all()` can initialize missing tables; it is not a versioned migration strategy for changing existing schemas.
- Make retries safe. A repeated indexing request should not create duplicate documents; a repeated payment must not charge twice.
- For external side effects, decide how state and delivery are reconciled. A transaction cannot atomically include an arbitrary email API. An outbox can record an event in the same database transaction, with a worker delivering it using a stable idempotency key.
- Prefer preparing replacement data and switching it into use over deleting the working data before a replacement has succeeded.

Review read-then-write operations and delete-before-replace workflows explicitly. Their failure and concurrency behavior matters even when the happy path works.

## 10. Error handling, deadlines, retries, and cancellation

Write the behavior for dependency failure before implementing a fallback:

| Situation | Example behavior | Transferable rule |
| --- | --- | --- |
| Optional cache unavailable | Continue uncached | Acceleration should not become a correctness dependency |
| Preferred shipping quote provider unavailable | Use an explicitly allowed alternative and report it | A fallback must preserve acceptable semantics |
| Required database unavailable | Return a dependency failure | Do not invent success when the source of truth is unavailable |
| No matching records | Return a successful empty result | A valid negative outcome differs from an outage |
| Export or stream cut off | Mark failure; do not publish as complete | Partial work is not completed work |
| Provider rate limit | Bound or defer attempts and expose safe status | Avoid a retry storm |

Catch exceptions where you can make a meaningful decision: an adapter can translate a provider exception; a use case can select an allowed fallback; a route can choose an HTTP response. Unexpected errors need internal diagnostic context and a safe public response. Catching `Exception` everywhere and returning `None` conceals defects.

Set both dependency timeouts and an overall operation deadline. Independent ten-second calls, queueing, retries, and backoff can otherwise accumulate into a much longer request. Retrying a non-idempotent operation can duplicate effects; unlimited retries can worsen an outage. If retries are appropriate, bound attempts/time, use backoff with jitter, and respect available provider guidance.

Cancellation means the caller stopped waiting. It does not necessarily stop a database query, thread, subprocess, or remote job. Define cleanup and ownership explicitly. For offloaded work, retain its capacity slot until the underlying operation actually finishes, even if its caller has stopped waiting.

For a stream, distinguish provisional events, successful final completion, and terminal failure. Once headers are sent, an HTTP status cannot describe a later failure; the stream protocol needs an error event. Keep partial/error responses out of completed-result caches.

## 11. Async, threads, processes, and capacity

| Mechanism | Purpose | Common mistake |
| --- | --- | --- |
| Async I/O | Let other tasks progress while awaiting I/O | Assuming `async def` makes synchronous calls nonblocking |
| Thread offload | Run blocking I/O/library code away from the event loop | Starting unbounded work or assuming cancellation kills a thread |
| Worker processes | Serve work in separate processes | Forgetting each worker has its own memory, clients, and limits |
| Semaphore / bounded pool | Limit concurrent access to a constrained resource | Limiting active work while allowing an unlimited waiting backlog |
| Durable job queue | Handle work beyond a request's lifetime with recovery | Treating an in-process background task as durable work |

For ordinary CPU-heavy Python work, threads usually do not provide the parallelism one might expect on a conventional GIL-enabled runtime; native libraries that release the GIL can behave differently. Choose processes, a worker service, or another execution model based on measurement and the actual runtime/library.

Python's [thread-offload documentation](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.to_thread) explains that runtime qualification; its cancellation sections explain why task cancellation and underlying work need separate consideration.

For example, a limit of four active calls per worker allows up to eight calls across two workers. Database/HTTP pools also multiply with worker count. A per-process semaphore is not a global provider rate limit across processes or machines.

Also bound waiting work: queue length, admission control, maximum upload size, batch size, and request deadlines. A semaphore alone does not stop a million tasks from being created. For very large input sets, use a bounded producer/consumer design instead of constructing a task for every item.

For important background work, design status, ownership, retries, deduplication, and recovery after a worker crashes. You can use the relevant platform's scheduler/queue; choose it according to durability and operational requirements.

## 12. Testing: several questions require several kinds of tests

| Test kind | Question it answers | Typical scope | Portable example |
| --- | --- | --- | --- |
| Unit | Is this rule correct? | One unit with controlled dependencies | Self-approval is rejected |
| Application/use-case | Does the workflow make the right decisions? | Real application functions with fake adapters | Approve once; repeat without duplicate writes |
| API/contract | Does the public protocol behave correctly? | Routing, validation, serialization, controlled dependencies | Missing expense produces the documented error |
| Integration | Does the adapter work with its actual dependency? | Isolated real database or external test service | Two sessions cannot both update the same version |
| Smoke | Does an essential deployed workflow work? | Small bounded request count | Approve a designated test expense and read it back |
| End-to-end | Does the complete user journey work? | User entry point through persistence | Sign in, submit, approve, and view status through the UI |
| Load/performance | What happens under a defined workload? | Controlled repeated requests | Concurrent approvals meet error and latency targets |
| Domain evaluation | Are outputs useful against reviewed references? | Labeled cases and explicit metrics | Measure recommendation relevance or extraction accuracy |

A smoke test can exercise an end-to-end path, but its purpose is a small availability check. It does not replace broader correctness or browser coverage. Likewise, a domain evaluation can reveal poor outputs while ordinary API tests all pass.

For each use case, start with a behavior table:

| Expense approval scenario | Expected result | Additional property to verify |
| --- | --- | --- |
| Valid authorized approval | Approved response | Exactly one state transition |
| Missing expense | Not found | No writes |
| Submitter tries self-approval | Forbidden | No writes or notification |
| Amount exceeds authority | Forbidden | No writes |
| Repeated authorized approval | Existing approved state | No duplicate audit/event |
| Concurrent update | Explicit conflict or documented resolution | Never overwrite an unexpected version |
| Database unavailable | Safe dependency failure | No fabricated successful approval |
| Cancellation after dispatch | Documented outcome | State can be reconciled; do not promise an external effect was undone |

Map errors to your actual API policy. For example, inaccessible records may deliberately look like missing records; request validation and business-rule validation need not use the same status. Document and test your choice.

A useful unit test has a small setup, one action, and assertions about the behavior that matters. Test boundaries and properties, not every line. Include malformed input, empty results, duplicates, limits, failures, and repeat operations where they affect correctness. Parameterize genuine variations instead of duplicating entire test bodies.

## 13. Test doubles, fixtures, and regression tests

A **stub** supplies predetermined answers. A **fake** implements a simplified collaborator, like the in-memory expense repository. A **mock** records interactions for assertions. Use a real pure function when it is cheap; replace external I/O where isolation matters.

For a Python async API, fixtures can combine dependency overrides, `AsyncMock`, and an in-process ASGI client. That exercises routing and serialization without starting real service connections. Test async collaborators with awaited behavior; an ordinary mock can accidentally hide a missing `await`.

Patch the name where the code under test looks it up, rather than assuming patching its original definition changes every imported reference. See [Python's guidance on where to patch](https://docs.python.org/3.12/library/unittest.mock.html#where-to-patch). Use fixtures for shared setup/lifecycle, with a scope that does not leak mutable state between tests; see [pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html).

Keep assertions strict:

```python
# This accepts a broken success path:
assert response.status_code in (200, 500, 503)

# A success test needs the promised result:
assert response.status_code == 200
assert response.json()["status"] == "approved"
```

Then write separate failure tests expecting the specific error contract. Interaction assertions are valuable for effects: no duplicate payment, no write on forbidden input, no caching a partial stream. Asserting every private helper call makes refactoring unnecessarily difficult.

Offline tests should not accidentally contact live infrastructure or paid providers. A test-level socket guard can catch many accidental connections; it is not a comprehensive network sandbox. Integration tests explicitly opt into real dependencies and own uniquely named test resources. Cleanup belongs in `finally` or fixtures even when assertions fail.

When a defect occurs: capture a reproducer, add a test that would detect it, fix the behavior, run the affected checks, and record what changed. Examples include a provider disconnect incorrectly reported as success or a filter ignored by an adapter. A test is useful if the faulty behavior makes it fail; its mere presence is not evidence.

Tests using short wall-clock sleeps and tight timing thresholds can become flaky on a loaded CI machine. Prefer events/barriers to coordinate concurrency, assert safety invariants separately from speed, and collect performance claims through controlled benchmarks.

## 14. Smoke tests, performance evidence, and observability

A portable smoke workflow is: check readiness, perform one representative action against safe test data, read it back, verify the essential outcome, and clean up where appropriate. Give the run a unique identifier and a bounded time/call budget. Avoid real payments or customer notifications unless a designated test environment and authorization make them appropriate.

Seed an isolated known record or accept an explicit fixture ID and verify its prerequisites. A fresh clone's changing live data should not decide whether your smoke test is meaningful.

Sending the same request twice and checking the second hit does not independently prove the first request was a miss; an earlier run may already have cached it. For cache performance, establish an isolated namespace or fixture version rather than clearing a user's database or changing question wording unpredictably.

For load testing, write down the workload before interpreting results:

- Endpoint, input distribution, dataset/version, workers, concurrency, and resource limits.
- Warm-up, measurement duration, number of requests, repeated trials, and pacing model.
- Cache policy, dependency behavior, timeout/retry policy, and provider quota.
- Latency distribution, successful throughput, failures/timeouts, and in-flight/cancelled work.

P50 describes the median; p95 describes the latency below which about 95% of the measured sample falls. A few successful requests cannot establish a dependable tail-latency claim. Failed requests must remain in error accounting rather than disappearing from a “successful latency” chart.

Isolate the mechanism you are changing with a controlled benchmark, then measure the real system. Warming, shared machine load, different datasets, and provider variability can confound before/after comparisons. Record these limitations before attributing a speed difference to one code change.

Use **logs** for events and diagnostics, **metrics** for aggregate rates/counts/distributions, and **traces** for the stages of a request. Carry a correlation ID across HTTP and background work. Record actual outcomes and fallback/cache state. Keep sensitive input out of default telemetry and avoid duplicate logging at every layer. An instrumentation/exporter failure should not normally turn a successful business operation into a failure; compliance-critical audit storage may need a different, explicit policy.

## 15. Delivery habits you can reuse

Configuration and a lockfile make an environment more reproducible; they do not remove platform differences. Keep runtime, test, and heavy optional dependencies deliberately scoped. For example, run image-processing integration checks in an environment with those dependencies instead of installing heavy optional libraries into every unit-test runner.

A useful CI sequence is: formatting/lint checks, meaningful type checks, fast offline tests, isolated adapter integration tests, artifact build, and a small environment-specific smoke check. Run expensive provider evaluations and load tests as explicit jobs. Separate failures caused by bad code, unavailable infrastructure, and an invalid test fixture.

Pin the test toolset as well as runtime dependencies. Inspect actual configuration: a linter configured only for import order or a type checker configured to ignore errors provides limited protection. Installing a tool is different from enforcing its checks.

Prefer small reviewable changes with a clear problem, behavior change, test evidence, and known limitations. Run appropriate checks; do not claim tests were run merely because you wrote them. A useful change description might say: “A provider disconnect previously returned a completed-looking answer; incomplete streams now produce a terminal error and are never cached. Added API and stream regression cases.”

Reversible migrations, feature flags where warranted, and documented rollback steps help delivery. They do not replace sound contracts. Keep deployment credentials out of source control, preserve needed license notices, and avoid conflating a local development Compose file with an externally hosted service design.

Documentation should answer: what problem does it solve, how do I run it, how do I test it, what can fail, how do I diagnose it, and what is still incomplete? A run guide, architecture overview, implementation plan, and validation report serve different audiences. Keep such documents linked and update their status when the code changes.

## 16. Common design smells and how to improve them

Use this as a review aid for any codebase. A smell is a reason to investigate, not a demand for a rewrite.

| Signal | Risk | Improvement to consider |
| --- | --- | --- |
| Business logic imports a UI controller or HTTP route | Other entry points depend on presentation code | Move shared use cases below transport adapters |
| Unstructured dictionaries cross important boundaries | Invalid states and missing fields surface late | Named contracts and boundary validation |
| Dependencies are constructed in many unrelated places | Conflicting configuration and unclear lifetime | A composition root per entry point |
| Every repository method commits | Multi-step actions can partially persist | Explicit transaction ownership |
| Generic abstraction has no real consumers | Complexity without a useful contract | Remove it or define a small consumer-focused interface |
| Startup creates tables but no migrations exist | Schema changes are not reproducible | Versioned migrations with a defined execution owner |
| Check-then-write or delete-before-replace | Races and data gaps | Atomic writes, constraints, or prepare-and-switch |
| Broad exception handlers return empty values | Failures look successful | Typed failure contracts and narrow translation |
| Resources close only after successful startup | Leaks during partial initialization | Register cleanup immediately |
| Async functions call blocking libraries directly | One slow operation blocks unrelated work | Async adapters or bounded offload |
| Smoke checks rely on changing live records | Results vary with incidental data | Known fixtures and explicit prerequisites |
| Tests accept success or failure indiscriminately | Broken behavior passes | Assert each scenario's promised outcome |
| Quality tools run with checks disabled | Misleading confidence | Enforce useful rules incrementally |
| User action has no explicit target or authority | Valid execution acts on the wrong object | Target identifiers and authorization checks |
| Dependencies or images drift on rebuild | Unrepeatable artifacts | Lock/version dependencies and verify updates |

Also test repeated application startup/shutdown: a cached factory must not hand a new application a previously closed client.

## 17. A practical workflow for your next feature

1. Write one concrete user action and its intended outcome. Identify the actor and target resource.
2. List successful states, invalid input, authorization failures, conflicting updates, and dependency failures.
3. Define the input/output contract and invariants; choose the transaction and idempotency boundaries.
4. Implement the deterministic rules with direct tests.
5. Add the smallest use case that coordinates those rules and its dependencies.
6. Implement an external adapter; verify its contract against an isolated real dependency.
7. Add the HTTP/CLI/job adapter and test its public behavior.
8. Add diagnostics, timeouts, cleanup, and only the retries/fallbacks justified by the operation.
9. Run a bounded smoke check; measure performance if the change affects a meaningful performance question.
10. Review the diff, document behavior and limits, and run the checks CI will enforce.

If the feature is only a small reversible formatting change, scale the process down. If it moves money, changes permissions, or coordinates irreversible effects, scale validation and recovery design up. The amount of ceremony should follow the consequence and complexity of failure.

## 18. Learn by transferring it to a small project

Build a small expense approval API or ticket workflow to practice these ideas. Start with one feature and no extra infrastructure beyond what that feature needs.

| Exercise | What to build | What you should be able to explain |
| --- | --- | --- |
| Rule isolation | A pure approval/transition function with boundary tests | Why it can be tested without HTTP or a database |
| Dependency injection | A service accepting a repository and a fake for tests | How construction differs from business behavior |
| Persistence | A real repository and transaction integration test | What the fake cannot establish |
| Public contract | Success, validation, authentication/authorization, missing, conflict, and outage cases | Why each outcome is different |
| Repeat/concurrent calls | Duplicate-operation and version-conflict tests | Why retry safety and race safety are separate |
| Lifecycle | Start/stop twice with a fake resource that records closure | Who owns the resource, including partial startup |
| Failure handling | Slow dependency, timeout, disconnect, unavailable optional cache | What stops immediately and what may continue |
| Delivery | One startup command, test command, CI job, and smoke command | Which checks are offline, which need services, and which can cost money |
| Measurement | A controlled wait and a real endpoint benchmark | Why a synthetic improvement is not a whole-system speed guarantee |

Do not copy Redis, a workflow engine, tracing infrastructure, or a multi-container topology simply to make the architecture look sophisticated. Add a tool when a requirement justifies its operational cost.

## 19. Review checklist

Before considering a feature ready, verify the applicable items:

- The user intent, actor, target, successful outcomes, and failure behavior are explicit.
- The core rule can be read without understanding the web framework or vendor SDK.
- Modules have clear responsibilities; another adapter can call the use case without importing an HTTP router.
- Configuration and resource ownership have one understandable construction path.
- Important contracts have types and runtime validation where input is untrusted.
- Authentication, authorization, and business validation are distinct responsibilities.
- Related writes have a defined transaction boundary and database-enforced invariants.
- Repeated requests and concurrent updates have defined behavior.
- Blocking work, capacity limits, backlog, deadlines, and cancellation have been considered.
- Dependency failures do not become fake successful empty responses.
- Partial operations are not cached or published as completed operations.
- Tests verify promised outcomes; mocks do not replace the behavior being tested.
- Offline tests are isolated; integration fixtures own cleanup; smoke fixtures are reproducible.
- Performance claims include conditions, sample size, failures, and limitations.
- Telemetry is useful and safe; a failed optional exporter does not silently redefine business success.
- Startup, tests, diagnostics, migration, and recovery instructions are reproducible.
- CI enforces the checks you claim it enforces.

## Appendix A. Optional case study: the arXiv curator repository

This appendix is the only repository-specific part of the guide. Skip it when using the playbook elsewhere. Links below are relative to the original repository and may not resolve in a copied document. They illustrate responsibilities, not a required layout or proof that every boundary is ideal.

### Example layout

```text
src/
├── main.py             # Application startup and lifecycle
├── config.py           # Settings
├── dependencies.py     # Request dependency wiring
├── routers/            # HTTP adapters (also contains some workflow logic)
├── schemas/            # Request/response contracts
├── models/             # Persistence models
├── repositories/       # Storage operations
└── services/           # Use cases, rules, and external adapters
tests/                  # Unit, API, and integration checks
evals/                  # Domain evaluations and smoke/performance tooling
scripts/                # Operational commands
```

### Case-study limitations and recommended improvements

These are recommended follow-up changes, not changes performed by writing this guide.

| Observed issue | Why it matters | Better direction |
| --- | --- | --- |
| Shared workflow/finalization live in `routers/ask.py`; agent imports the router | Application logic depends on transport structure | Move workflow/result finalization to a service/application module; routes only adapt HTTP/SSE |
| Broad dictionary response structures | Missing fields and incompatible states can survive until runtime | Named result/citation/usage types at important boundaries |
| Multiple settings/database access paths (`config.py`, `dependencies.py`, `database.py`) | Configuration/lifecycle ownership is harder to follow | One composition path per entry point; explicit settings passed into constructors |
| Repositories commit internally | Related writes cannot easily share an atomic use case | Explicit transaction/unit-of-work boundary; repository writes without hidden commits |
| Generic base repository is not the concrete repository's contract | Abstraction promises differ from actual use | Small consumer-specific interfaces, or remove unused abstraction |
| `metadata.create_all()` during startup | Does not express ordered schema changes | Versioned migrations with an explicit execution owner |
| Read-then-write upsert and delete-before-replace indexing paths | Races, duplicates, or temporarily missing data | Database uniqueness/atomic upsert; stable write IDs; prepare-and-switch where warranted |
| Some dependency wrappers broadly catch/log raw exceptions | Can hide defects or expose provider details | Translate known errors once; log safe contextual diagnostics; preserve cancellation |
| Lifespan cleanup registered only after startup work | Partial startup or cleanup failure can leak resources | `try/finally` or an exit stack with per-resource cleanup ownership |
| Blocking database/indexing work remains in some async ingestion code | Request-path fixes do not make every async function nonblocking | Audit each I/O call; use appropriate async APIs or controlled offload; keep sessions scoped correctly |
| Smoke fixture depends on particular papers | Fresh installations have different data | Known isolated smoke fixture or explicit fixture prerequisites |
| Some test assertions only check shape/existence | A stub or placeholder can pass without proving behavior | State the promised outcome and assert it; remove/mark placeholders honestly |
| Type errors are broadly ignored; import linting is the main lint rule | Apparent tooling gives weak protection | Incrementally enforce useful type checks and error/lint rules; pin the test toolset |
| Application can answer an ambiguous “this paper” request without a target | Valid technical execution can violate user intent | Explicit scope IDs/selection, clarification behavior, and tests for intent preservation |
| Several images use moving tags | Rebuilding later may change dependencies | Deliberately version deployment artifacts and verify updates |

An additional caveat: application-scoped clients are often appropriate, but a cached/global factory does not automatically manage their lifetime. Reopening an application in tests must not silently reuse a previously closed client. Test that lifecycle when introducing app factories or repeated startup/shutdown.

### Source examples

Use the source files as worked examples, including their limitations:

| Topic | Read next |
| --- | --- |
| Construction and dependency injection | [`src/main.py`](src/main.py), [`src/dependencies.py`](src/dependencies.py), [`src/db/factory.py`](src/db/factory.py) |
| Pure logic and mathematical tests | [`src/services/evidence.py`](src/services/evidence.py), [`evals/metrics.py`](evals/metrics.py), [`test_eval_metrics.py`](tests/unit/services/test_eval_metrics.py) |
| Repository and transaction caveats | [`src/repositories/paper.py`](src/repositories/paper.py), [`src/db/interfaces/postgresql.py`](src/db/interfaces/postgresql.py) |
| Dependency adapters and lifecycle | [`src/services/embeddings/jina_client.py`](src/services/embeddings/jina_client.py), [`src/services/cache/factory.py`](src/services/cache/factory.py) |
| API failure contracts | [`src/routers/ask.py`](src/routers/ask.py), [`tests/api/routers/test_ask.py`](tests/api/routers/test_ask.py) |
| Concurrency and cancellation | [`src/services/async_io.py`](src/services/async_io.py), [`test_async_io.py`](tests/unit/services/test_async_io.py) |
| Fixtures and integration isolation | [`tests/api/conftest.py`](tests/api/conftest.py), [`tests/conftest.py`](tests/conftest.py), [`test_evidence_search.py`](tests/integration/test_evidence_search.py) |
| Smoke/load/reporting | [`evals/smoke.py`](evals/smoke.py), [`evals/matrix.py`](evals/matrix.py), [`evals/reports/VALIDATION.md`](evals/reports/VALIDATION.md) |
| Operational workflow | [`scripts/start.sh`](scripts/start.sh), [`scripts/test-container.sh`](scripts/test-container.sh), [CI workflow](.github/workflows/tests.yml) |

## Further reading

The linked official Python, pytest, and SQLAlchemy documentation explains the resource, mocking, fixture, and transaction semantics used in this guide. Select documentation matching your project's actual dependency version when implementing these ideas.
