# Architectural Design

**Project:** _[Your project name]_
**Team:** _[Team NN]_
**Client:** _[Client name and organization]_
**Version:** 0.1

---

_**How to use this template.** Instructions appear in italic square brackets. Fill in underneath them and leave them in place until the document is stable. Every section says which checkpoint it is due at. A section that is not due yet stays as it is; do not fill it with guesses to make the document look finished._

_**What this document is.** Your system's **architecture-of-record**: the one map of the whole system, every use case area, every component, every external system, and the few decisions that are expensive to change later. It is **breadth-complete and depth-shallow**. Every part of the system is named, and nothing is designed further than its responsibility. How one use case works inside its component is a design-of-record, which comes in week 7, one per use case area, and it is written against real code._

_**What it is not.** A second copy of your requirements. The specification says what the system must do and how well; this document says how the system is shaped to do it. It **cites** `UC-*`, `CO-*`, `SEC-*`, `PER-*` and the rest by identifier and never restates them. A threshold that appears here and nowhere in the specification is a requirement hiding in the wrong document._

_**The test for what belongs here.** Decide now what is hard to reverse, affects the whole system, and is forced by a quality attribute or a constraint: how many deployables, where the data lives, how users sign in, which external systems you depend on. Leave to per-area design what is local and cheap to change: class names, endpoint shapes, table columns._

_**Structure.** The sections follow **arc42** (Starke and Hruschka), with **C4** diagrams (Simon Brown) for context and containers, written as mermaid so they diff in git. All twelve arc42 sections are here in arc42's order, numbering, and titles. The three subsections whose content another document already owns (the requirements overview, the stakeholders, and the quality requirements overview) are kept as one-line links to that document, so the numbering matches arc42's and nothing is written twice. arc42 orders sections by topic, not by when you write them, so Checkpoint 1 covers sections 1–5, 8, and 9, and sections 6 and 7 come later. The full worked example is Project Pulse's [architecture-of-record](https://github.com/Washingtonwei/project-pulse/blob/main/docs/design/architectural-design.md); read it for the shape, then write your own, because your client's quality attributes are not Project Pulse's.]_

## Identifiers

_[The new identifiers this document creates. Everything else it cites keeps the identifier of the document that owns it.]_

| Space | For | Example |
|---|---|---|
| `KD-<slug>` | Key architectural decisions | `KD-single-deployable` |
| `QS-<slug>` | Quality scenarios | `QS-cross-employee-order-denied` |
| `RISK-<slug>` | Technical risks | `RISK-payroll-api-unavailable` |
| `TD-<slug>` | Technical debt the architecture knowingly carries | `TD-no-rate-limiting` |

_[These are slugs, like every other identifier in your project, so an inserted decision renumbers nothing and a citation says what it points at. Project Pulse uses the same form: `KD-modular-monolith`, `QS-cross-team-denial`.]_

## Revision History

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | | | Initial draft for Checkpoint 1 |

---

## 1. Introduction and Goals

_Due: Checkpoint 1._

### 1.1 Requirements overview

_[Your [specification](../requirements/software-requirements-specification.md) and your [use cases](../requirements/use-cases.md) are the requirements overview. Link them here; do not summarize them.]_

### 1.2 Quality goals

_[The **three** quality attributes that most shape your system, in priority order. Pick them from section 9 of your [specification](../requirements/software-requirements-specification.md) and cite their identifiers. If you cannot rank them, ask your client which one they would give up first; that answer is the ranking._

_These are usually the top rows of the table in section 9.1, and the two do different jobs. Here, say why each goal matters to your client. There, say which decision it forces._

_Example, from the Cafeteria Ordering System:]_

| Priority | Quality goal | Specification handles | Why it shapes the architecture |
|---|---|---|---|
| 1 | _Payroll data stays confidential_ | _`SEC-payroll-auth`, `SEC-employee-own-orders`_ | _Orders are paid by payroll deduction, so an order record carries an employee's pay account. A leak is a legal problem, not a bug._ |
| 2 | _Orders placed before 10:00 are not lost_ | _`ROB-order-persisted`, `AVL-lunch-window`_ | _The lunch rush is the only load that matters, and a lost order is a hungry employee with a payroll charge._ |
| 3 | _Cafeteria staff can run it without IT_ | _`CO-no-dedicated-ops`, `MNT-menu-self-service`_ | _Nobody on the cafeteria side can deploy, restart, or patch anything._ |

### 1.3 Stakeholders

_[Your stakeholders are profiled in section 3.1 of [vision and scope](../requirements/vision-and-scope.md). Link it here; do not copy it.]_

## 2. Architecture Constraints

_Due: Checkpoint 1._

_[The constraints the architecture has to honor. They are already written as `CO-*` in section 2.4 of your specification, and `OE-*` in section 2.3; **list the identifiers here, do not restate them.** Add one sentence only where a constraint narrows an architectural choice in a way that is not obvious from its text._

_Your technology stack is a constraint only if something external fixes it: the client's IT department, an existing system, or the person who maintains this after you graduate. A stack your team chose is a decision, and it goes in section 9 with the alternative you rejected.]_

## 3. Context and Scope

_Due: Checkpoint 1._

_[One C4 context diagram: your system as a single box, every kind of user, and **every external system** it talks to (email, payment, an identity provider, a client database, an LLM, a file store). An external system discovered halfway through the build is a schedule risk you could have seen at the start._

_Your specification already lists the external systems. Every system named in a software interface (`SI-*`, section 8.3), a communications interface (`CI-*`, section 8.5), or a dependency (`DE-*`, section 2.5) is a box here. A box with none of those behind it is an interface your specification is missing, so add it there too._

_This is your project's one context diagram. Section 4.1 of [vision and scope](../requirements/vision-and-scope.md) holds the first draft: redraw it here in C4, then replace the drawing there with a link to this section, so there is one diagram to keep current._

_arc42 divides context into a **business context** (who and what crosses the boundary) and a **technical context** (the channels and protocols). This diagram is the business context. The protocols go on the arrows of the container diagram in section 5.1._

_The **trust boundary** is not drawn here. You name it in writing in section 8.1, as Project Pulse does._

_Example:]_

```mermaid
C4Context
    title System Context: Cafeteria Ordering System

    Person(patron, "Patron", "Employee ordering a meal")
    Person(staff, "Cafeteria Staff", "Prepares and delivers orders")
    Person(menu, "Menu Manager", "Maintains the daily menu")

    System(cos, "Cafeteria Ordering System", "Takes, prepares, and delivers meal orders")

    System_Ext(payroll, "Payroll System", "Deducts meal payments from pay")
    System_Ext(sso, "Corporate Sign-On", "Authenticates employees")
    System_Ext(email, "Corporate Email", "Order confirmations")

    Rel(patron, cos, "Orders meals")
    Rel(staff, cos, "Fulfils orders")
    Rel(menu, cos, "Edits menu")
    Rel(cos, payroll, "Submits payment requests")
    Rel(cos, sso, "Verifies identity")
    Rel(cos, email, "Sends confirmations")
```

RevView/OMNI's business context is:

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 50, "rankSpacing": 60, "curve": "stepAfter"}}}%%
flowchart TB
    team(["Project Team Member<br/>[Person]<br/>Author, reviewer, or moderator/coordinator"])
    omni["RevView/OMNI<br/>[Software System]<br/>Manages formal reviews and their evidence"]

    subgraph external["External Systems"]
        direction LR
        jira["Jira<br/>[Software System]<br/>Tickets and change context"]
        svn["SVN<br/>[Software System]<br/>Revisions and diffs"]
        jenkins["Jenkins<br/>[Software System]<br/>Build and test results"]
        identity["Identity Service<br/>[Software System]<br/>Authenticates users; provider TBD"]
        notification["Notification Service<br/>[Software System]<br/>Delivers notifications; provider TBD"]
    end

    team -->|Uses| omni
    omni -->|Tickets| jira
    omni -->|Revisions| svn
    omni -->|Results| jenkins
    omni -->|Login| identity
    omni -->|Alerts| notification

    classDef person fill:#08427b,stroke:#052e56,color:#fff,stroke-width:2px
    classDef system fill:#1168bd,stroke:#0b4884,color:#fff,stroke-width:2px
    classDef externalSystem fill:#999,stroke:#666,color:#fff,stroke-width:2px
    class team person
    class omni system
    class jira,svn,jenkins,identity,notification externalSystem
    style external fill:transparent,stroke:#888,stroke-dasharray:5 5
    linkStyle default stroke:#444,stroke-width:1.5px
```

RevView/OMNI owns review workflow state, assembled evidence references, assessments, findings, and exports. Jira, SVN, and Jenkins remain authoritative for the engineering records they already own. The boxes trace to Jira (`SI-jira-read`, `DE-jira-interface`), SVN (`SI-svn-read`, `DE-svn-interface`), Jenkins (`SI-jenkins-read`, `DE-jenkins-interface`), the identity service (`SI-identity-provider`, `DE-identity-interface`, `SEC-authenticated-access`), and the notification service (`CI-review-notification`, `DE-notification-interface`). The exact identity and notification services are intentionally not named until AppliedAvionics confirms them.

## 4. Solution Strategy

_Due: Checkpoint 1._

_[Three to five bullets: the few moves that shape everything else. arc42 suggests four kinds: the technology you build on, how the system is divided at the top level, how the quality goals in section 1.2 are met, and any organizational choice that shapes the code (who maintains what, what you buy instead of build)._

_Each bullet is one sentence, and it cites what explains it: the key decision in section 9.2 where one exists, and otherwise the quality goal and the building block in section 5 it shapes. Keep it short; the reasoning lives in section 9. A bullet that cites nothing is either not load-bearing, or it is a decision you have not written down yet._

_Example:]_

- _**One deployable with one managed database** (`KD-deployment-shape`), because nobody on the cafeteria side can operate infrastructure (quality goal 3)._
- _**Payment is the only component that talks to the Payroll System** (section 5.2), so payroll data crosses the trust boundary in exactly one place (quality goal 1)._
- _**Divided by use case area**, Ordering, Menu, and Delivery, each owning its own rules, so a menu change never touches ordering code (quality goal 3, `MNT-menu-self-service`)._

## 5. Building Block View

_Due: Checkpoint 1. This section is most of what your TA checks._

### 5.1 Containers

_[One C4 container diagram: the separately running or separately stored pieces inside your system box. For most projects that is a front end, a back end, and a database, and sometimes a file store. Name each container's technology. Every external system from section 3 appears again here, attached to the container that talks to it._

_Label every arrow with what it does and the protocol it uses ("Sends confirmations [SMTP]"). Those protocols are arc42's technical context._

_Under the diagram, one or two sentences on **why the system is divided this way**, citing `KD-deployment-shape`. A reader who sees three containers should not have to guess why there are not seven._

_Three containers is a normal answer. If you have more than five, check each one against section 9: which decision, driven by which quality attribute, requires it to run separately?_

_Example:]_

```mermaid
C4Container
    title Container Diagram: Cafeteria Ordering System

    Person(patron, "Patron", "Employee ordering a meal")
    Person(staff, "Cafeteria Staff", "Prepares and delivers orders")
    Person(menu, "Menu Manager", "Maintains the daily menu")

    System_Boundary(cos, "Cafeteria Ordering System") {
        Container(web, "Web Front End", "Vue.js", "Ordering, menu, and fulfilment screens in the browser")
        Container(app, "Application", "Java / Spring Boot", "Every business rule; serves the front end")
        ContainerDb(db, "Database", "PostgreSQL", "Orders, menus, and delivery slots")
    }

    System_Ext(payroll, "Payroll System", "Deducts meal payments from pay")
    System_Ext(sso, "Corporate Sign-On", "Authenticates employees")
    System_Ext(email, "Corporate Email", "Order confirmations")

    Rel(patron, web, "Orders meals", "HTTPS")
    Rel(staff, web, "Fulfils orders", "HTTPS")
    Rel(menu, web, "Edits menu", "HTTPS")
    Rel(web, app, "Calls", "JSON/HTTPS")
    Rel(app, db, "Reads and writes", "JDBC")
    Rel(app, payroll, "Submits payment requests", "not yet known: RISK-payroll-api-unavailable")
    Rel(app, sso, "Verifies identity", "OpenID Connect")
    Rel(app, email, "Sends confirmations", "SMTP")
```

_The system is one application and one database because nobody on the cafeteria side can operate more (`KD-deployment-shape`). The front end is a separate container only because it runs in the browser; it ships inside the application's package._

RevView/OMNI's containers are:

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 70, "rankSpacing": 80, "curve": "stepAfter"}}}%%
flowchart LR
    team(["Project Team Member<br/>[Person]<br/>Author, reviewer, or moderator/coordinator"])

    subgraph omni["RevView/OMNI — System Boundary"]
        direction LR
        web["Web Interface<br/>[Container: HTML / CSS / JavaScript]<br/>Review screens in the browser"]
        app["Application<br/>[Container: Python; framework TBD]<br/>Review workflow and integrations"]
        db[("Review Database<br/>[Container: Relational database; engine TBD]<br/>Structured review data")]
        store["Artifact Store<br/>[Container: File or object storage; engine TBD]<br/>Review evidence and exports"]

        web -->|"API<br/>[JSON / HTTPS]"| app
        app -->|"Data<br/>[TBD]"| db
        app -->|"Files<br/>[TBD]"| store
    end

    subgraph external["External Systems"]
        direction TB
        jira["Jira<br/>[Software System]<br/>Tickets"]
        svn["SVN<br/>[Software System]<br/>Revisions"]
        jenkins["Jenkins<br/>[Software System]<br/>Build results"]
        identity["Identity Service<br/>[Software System]<br/>Provider TBD"]
        notification["Notification Service<br/>[Software System]<br/>Provider TBD"]
    end

    team -->|"Uses<br/>[HTTPS]"| web
    app -->|"Tickets<br/>[TBD]"| jira
    app -->|"Revisions<br/>[TBD]"| svn
    app -->|"Results<br/>[TBD]"| jenkins
    app -->|"Login<br/>[TBD]"| identity
    app -->|"Alerts<br/>[TBD]"| notification

    classDef person fill:#08427b,stroke:#052e56,color:#fff,stroke-width:2px
    classDef container fill:#438dd5,stroke:#2e6295,color:#fff,stroke-width:2px
    classDef externalSystem fill:#999,stroke:#666,color:#fff,stroke-width:2px
    class team person
    class web,app,db,store container
    class jira,svn,jenkins,identity,notification externalSystem
    style omni fill:transparent,stroke:#777,stroke-width:2px,stroke-dasharray:5 5
    style external fill:transparent,stroke:#888,stroke-dasharray:5 5
    linkStyle default stroke:#444,stroke-width:1.5px
```

The Web Interface is separate because it executes in each user's browser. Workflow, authorization, validation, and external integrations remain together in the Application, while structured review state and potentially large review artifacts have separate persistence responsibilities. External connections trace to the same `SI-*`, `CI-*`, `DE-*`, and `SEC-*` identifiers named under the context diagram. The team must record the final single-versus-multiple-deployable decision in section 9.2 after confirming the client's hosting constraints.

### 5.2 Use case areas and components

_[One row per use case area in your [use cases](../requirements/use-cases.md), taken from the area column of [traceability.md](../traceability.md) section 1, plus one row per **cross-cutting component** that no single area owns (authentication, notifications, file handling, an integration with an external system). A use case area with no row is a part of your system with no home; a component with no area and no cross-cutting reason is one nobody asked for._

_**Responsibility** is one sentence, what the component owns, not how it works. **Depends on** names other components and external systems, never classes. **Status** is `provisional` until the component has been built through at least one use case, and `proven` after that. At Checkpoint 1 every row is `provisional`; Checkpoint 2 turns at least one to `proven`._

_Project Pulse's component tables also name each component's package. They can because its code exists; yours does not yet, so a row here is a name and a responsibility, and packages come with the design-of-record in week 7._

_Example:]_

| Use case area | Component | Responsibility | Depends on | Status |
|---|---|---|---|---|
| _`ORD`_ | _Ordering_ | _Owns an order from placement to cancellation, and the cut-off rules_ | _Menu, Payment, Identity_ | _provisional_ |
| _`MNU`_ | _Menu_ | _Owns daily menus and item availability_ | _Identity_ | _provisional_ |
| _`DEL`_ | _Delivery_ | _Owns delivery slots and the staff's fulfilment queue_ | _Ordering, Notification_ | _provisional_ |
| _(cross-cutting)_ | _Payment_ | _The only component that talks to the Payroll System_ | _Payroll System_ | _provisional_ |
| _(cross-cutting)_ | _Identity_ | _Maps a signed-on employee to a role_ | _Corporate Sign-On_ | _provisional_ |
| _(cross-cutting)_ | _Notification_ | _Sends every email the system sends_ | _Corporate Email_ | _provisional_ |

| Use case area | Component | Responsibility | Depends on | Status |
|---|---|---|---|---|
| `REV` | Review Preparation | Owns review creation, evidence assembly, and package-readiness validation | Integration Gateway, Artifact Management, Identity, Jira, SVN, Jenkins | provisional |
| `NOT` | Review Coordination | Owns reviewer assignment state and notification attempts | Notification, Identity, Review Database | provisional |
| `ASS` | Review Assessment | Owns section assessments and findings tied to review evidence | Artifact Management, Export (reads the Review Checklist template's Checklist Items; [design/ass.md](ass.md)), Identity, Review Database | provisional |
| `CLS` | Review Closure | Owns closure state and the retained evidence set for a completed review | Artifact Management, Export (commits the retained evidence set to SVN until the Artifact Store exists; [design/cls.md](cls.md)), Review Assessment (reads Section Assessments and findings), Identity, Review Database | provisional |
| (cross-cutting) | Integration Gateway | Isolates workflow code from sandbox- and production-specific engineering-tool interfaces | Jira, SVN, Jenkins | provisional |
| (cross-cutting) | Identity | Maps an authenticated internal identity to application roles and review assignments | Approved Identity Service | provisional |
| (cross-cutting) | Notification | Sends reviewer and moderator notifications and records their delivery outcome | Approved Notification Service | provisional |
| (cross-cutting) | Artifact Management | Stores and retrieves diffs, checklists, review records, and build evidence with provenance | Artifact Store, Review Database | provisional |
| (cross-cutting) | Export | Generates the Excel Review Checklist and Word Review Record and commits them with the Diffs through the Integration Gateway | Artifact Management, Review Database, Integration Gateway | provisional |

_[Check before Checkpoint 1: every area in your use case file appears in the first column, and every external system in section 3 appears in some Depends on cell.]_

## 6. Runtime View

_Due: Checkpoint 2. [One sequence diagram, for the use case your proving slice builds, from the user's action through every container and external system it touches. Leave this section empty until the slice exists; a sequence diagram of code nobody has written describes a guess._

_Draw it as a mermaid `sequenceDiagram`, and name the participants exactly as the containers in section 5.1 name them. If the use case calls an external system, show what happens when that system fails or does not answer; arc42 counts error scenarios among the most useful runtime views. Under the diagram, a sentence or two on anything a reader would not guess from it. Cite the use case by its `UC-*` identifier; do not restate its steps.]_

**Proving slice:** `UC-REV-assemble-materials`. It is the riskiest use case because it is the only one that reads from all three external systems, Jira, SVN, and Jenkins, through the Integration Gateway, so it is the first to expose `RISK-sandbox-integration-unproven` and `RISK-svn-from-python` (section 11). The sequence diagram is drawn here once the slice runs.

## 7. Deployment View

_Due: Checkpoint 3. [Filled in once your pipeline exists, after week 11. Three things:_

- _**Where each container runs.** Every container in section 5.1 is mapped to the host, service, or device it runs on, in each environment you have (at least development and production). A table is enough; a diagram helps once there are more than two hosts._
- _**How a change gets there.** From a merged pull request to production: what builds it, what tests it, and where it is released first._
- _**What survives a restart.** Which state is in the database or a file store, and which is lost when the application restarts._

_Section 4.4 of [vision and scope](../requirements/vision-and-scope.md) says who can operate the system and where its users are. Cite it; this section says how the deployment meets it.]_

### Open deployment question

**Status:** Open; settle by Checkpoint 3. **Owner:** Ethan Nguyen, tracking the answer with the team. Client questions go through Francisco Lugo Gonzales to Sumalee Rodolph and AppliedAvionics IT, following the [team contract](../team-contract.md#2-communication).

Where will the application and PostgreSQL run in staging and production, under whose account and budget, and what happens if student credits expire? Who owns access and operations after December and after May? What will staging be, what data may each environment hold, who owns backups and recovery, and how will a checked release reach each environment and be rolled back?

Hosting and operating constraints remain unanswered in [OI-18](../requirements/OPEN-ISSUES.md#open); post-handoff maintainability is also tracked in OI-26. Ethan will record the confirmed answers here and update those issues, without assuming a provider, cost, or production access. This question follows [CI/CD section 4.10](https://washingtonwei.github.io/cosc-40943/modules/ci-cd/#410-where-will-your-project-run); it does not select or provision a deployment environment.

## 8. Crosscutting Concepts

**Synthetic demo identity exception (2026-12-05):** Ethan reports team agreement
to use Supabase Auth temporarily, with sign-in/sign-out and access restricted to
one configured shared test user. [Identity design](identity.md) defines the
guard, Author identity and session behavior. It supersedes deferred-auth notes
for the demo only. Corporate identity and `OI-23` remain open.

_[arc42 leaves this section an open list of concepts. This template fixes its first entry, 8.1 Security, because Checkpoint 1 asks for the trust boundary; 8.2 holds every other concept.]_

### 8.1 Security

The trust boundary for RevView-OMNI is the line between the user’s browser and the internal application environment. Browser-side code, client devices, and public network traffic are treated as untrusted; the web application server, authentication provider, and database are treated as trusted system components. Review data and authorization decisions are never accepted solely because they arrived from the client; every request is validated before it can access protected data.

`SEC-authentication`: Users authenticate through the client’s enterprise identity system rather than by creating a separate local account store for the application. The application relies on the organization’s sign-on infrastructure to verify employee identity, and access to non-public review data is denied unless a valid authenticated session or token is present. This keeps authentication aligned with the company’s existing security controls and avoids duplicating credential management.

`SEC-authorization`: Authorization is enforced at the application layer using the authenticated user’s identity and role, with least-privilege access by default. Reviewers can access only the review data needed for their assigned work, managers can see the records relevant to their responsibilities, and administrators can manage configuration or review structure only when explicitly permitted. Any action not explicitly allowed is denied, and role checks are applied before data is returned or updated.

`SEC-sensitive-data`: RevView-OMNI stores peer-review records and associated evaluation data in the application database, which is treated as a protected internal system. Sensitive values such as API keys, database credentials, and service-to-service tokens are stored in the client-managed deployment environment or secret store rather than in the repository or application source files. All data in transit is protected with TLS, and review records are retained only for the period required by the client’s review and accountability policies. This ensures that confidential employee and review information is not exposed to the browser or unauthorized internal users.
_Due: named at Checkpoint 1, detailed at Checkpoint 2._

_[Four short paragraphs. The last three each cite the `SEC-*` requirement they answer:_

- _**Trust boundary:** the line between what you control and what you do not. Name the container that is the boundary and what sits outside it (the browser, every external system). Every request that crosses it is authenticated and authorized, and it covers every path your deployable answers, framework endpoints included. Project Pulse's Security & Compliance section shows the shape in three sentences._
- _**Authentication:** how a user proves who they are, and who issues the credential (your system, the client's sign-on, a third party)._
- _**Authorization:** the roles, and the rule for what a user may see beyond their role (a patron sees only their own orders). The second part is where most real breaches happen._
- _**Sensitive data:** what personal or regulated data the system stores, in which container, and which external systems receive any of it. How long it is kept and how it is disposed of are already in section 7.4 of your specification; cite them._

_Secrets (passwords, API keys, connection strings) never appear in this document or in the repository. Say where they will live, not what they are.]_

### 8.2 Other concepts

_Due: Checkpoint 1, a subsection for every concept in the table below; then kept current, adding the file that shows each rule once code exists and a new concept whenever one appears. [Anything every component must do the same way. Your agent starts every session with no memory of the last, so a convention that is not written here gets reinvented each time. Write every concept now, while each is still cheap to choose; the last column says when a missing one would start to hurt._

_One short subsection each: the rule in one sentence, why, and the file that shows it done right once one exists. Put the one-line instruction in your charter too, citing this subsection, because the charter is what your agent always reads. Project Pulse's Crosscutting Concepts section is a worked example; its headings differ from this template's.]_

| Concept | The question it settles | When it usually bites |
|---|---|---|
| _Error handling_ | _What does a failure look like to the caller, and where is it caught?_ | _The second endpoint_ |
| _Time and time zones_ | _Whose clock decides a deadline, what zone is stored, and can a test set the time?_ | _The first deadline or "submitted late"_ |
| _API conventions_ | _What shape does every response take, and how are endpoints named?_ | _The second endpoint_ |
| _Code conventions_ | _Which libraries and idioms does every file use, and which are banned? (Formatting belongs to a formatter, not here.)_ | _The first file an agent writes_ |
| _Validation_ | _Where is input checked, and which check is the one that counts?_ | _The first form_ |
| _Configuration and secrets_ | _What differs between development and production, and where does it live?_ | _The first deploy_ |
| _Logging_ | _What is logged, at what level, and what must never be?_ | _The first bug you cannot reproduce_ |
| _Persistence and concurrency_ | _Where does a transaction begin and end, and what happens when two people edit at once?_ | _The first shared record_ |
| _Auditing_ | _Who changed what, and when?_ | _The first "who did this?"_ |
| _Testing_ | _Which kinds of test, at which layer, with what data?_ | _The first pull request_ |

**8.2.1 Error handling.** Every application failure is translated once at the trust boundary into a stable error code and safe message, while integration failures retain the name of the unavailable source; this prevents exception details from leaking and lets every screen handle failures consistently. An unavailable Jira, SVN, or Jenkins result is reported as unavailable, never as empty or passing (`SI-jira-read`, `SI-svn-read`, `SI-jenkins-read`). Shown in: [`backend/app/errors.py`](../../backend/app/errors.py), [`frontend/src/api.ts`](../../frontend/src/api.ts), and [`frontend/src/errors.ts`](../../frontend/src/errors.ts).

**8.2.2 Time and time zones.** Persist timestamps in UTC, display them in the configured organization time zone, Central Time (`America/Chicago`), and obtain current time through a replaceable clock; this keeps audit ordering deterministic and tests independent of a developer's machine. Shown in: not yet implemented.

**8.2.3 API conventions.** Browser-to-application APIs use versioned JSON resources and one success/error envelope, with nouns representing review resources and HTTP methods representing actions; this prevents each use case area from inventing an incompatible interface. The envelope is `{"data": …}` on success and `{"error": {"code", "message", "source"}}` on failure, where `code` is a stable upper-case identifier and `source` names the unavailable external system when there is one (section 8.2.1); first used by [`design/rev.md`](rev.md). A file download returns the file itself on success, as an attachment, and its errors keep the envelope ([`design/cls.md`](cls.md), 2026-12-05). Shown in: [`backend/app/errors.py`](../../backend/app/errors.py), [`backend/app/rev/router.py`](../../backend/app/rev/router.py), [`frontend/src/api.ts`](../../frontend/src/api.ts), [`frontend/src/errors.ts`](../../frontend/src/errors.ts), and, for downloads, [`backend/app/cls/router.py`](../../backend/app/cls/router.py).

**8.2.4 Code conventions.** Organize application code by the use case areas in section 5.2 and require external tools to be reached through adapter interfaces in the Integration Gateway; this keeps production-only details out of workflow logic. Shown in: [`backend/app/rev/`](../../backend/app/rev/) and [`backend/app/integration/`](../../backend/app/integration/).

**8.2.5 Validation.** The Application performs the authoritative validation before state changes or export, while browser checks are convenience only; this prevents direct API calls from bypassing completeness and authorization rules (`ROB-incomplete-package-blocked`, `SEC-role-based-review-access`). Shown in: not yet implemented.

**8.2.6 Configuration and secrets.** Load environment-specific endpoints, feature settings, and secret references at startup, reject missing required settings, and never commit credential values; this supports sandbox/production separation and one-maintainer operation (`CO-sandbox-development`, `SEC-no-production-credentials-in-development`, `CO-public-repository`). Shown in: not yet implemented.

**8.2.7 Logging.** Emit structured operational logs with request and review correlation identifiers, but never log credentials, tokens, source or diff content, or exported artifacts; this supports diagnosis without creating a second evidence leak. Every request is logged once with a generated request id (returned as `X-Request-ID`), method, path without the query string, status, and duration; assembly adds the review id. Logs go to the Application's console (`TD-logs-console-only`), and request counts by status are exposed at `GET /api/v1/metrics` (`TD-metrics-in-memory`). Shown in: [`backend/app/observability.py`](../../backend/app/observability.py).

**8.2.8 Persistence and concurrency.** Complete each workflow state change in one application transaction and reject an update based on a stale review version; this prevents two participants from silently overwriting review state. Shown in: not yet implemented.

**8.2.9 Auditing.** Record the authenticated actor, action, review identifier, result, and UTC time for every assignment, readiness, assessment, finding, export, and closure transition; this preserves who changed what without placing sensitive artifact content in the audit event (`FR-AUDIT-action-log`). Shown in: not yet implemented.

**8.2.10 Testing.** Test workflow rules against synthetic data, contract-test each external adapter against its sandbox, and keep production validation with AppliedAvionics personnel; this respects the production-access constraint while exposing interface mismatches early (`CO-sandbox-development`, `INT-sandbox-tool-integration`). Shown in: not yet implemented.

### 8.2.11 Static analysis

The pull request gate runs formatting, lint, and type checks before tests and the production build. The tools are the team's choices adopted in [PR #38](https://github.com/olehzu/RevView-OMNI/pull/38); they run locally and on GitHub's Linux runner without a separate analysis service. Keeping the gate in the existing Python/TypeScript toolchains supports `MNT-single-maintainer`. It catches mechanical defects; passing it does not establish use-case correctness.

| Tool | Why it was chosen | Command and working directory |
|---|---|---|
| Ruff formatter | Gives Python one consistent format, checked without modifying files. | `ruff format --check .`, from `backend/` |
| Ruff linter | Catches Python bug patterns such as undefined names and unused imports. | `ruff check .`, from `backend/` |
| Python module docstring check | Requires a nonempty module docstring in every repository Python file, including private modules and package initializers. | `python scripts/check_module_docstrings.py`, from `backend/` |
| mypy | Checks Python type consistency before runtime. | `mypy app tests`, from `backend/` |
| Prettier | Applies one frontend formatting policy; the gate checks it without writing changes. | `npm run format:check`, from `frontend/` |
| oxlint | Checks frontend bug patterns and use of shared JSX controls, and treats warnings as failures. | `npm run lint`, from `frontend/` |
| TypeScript compiler | Checks TypeScript and React types; also owns unused-variable reporting. | `npm run typecheck`, from `frontend/` |

The team rejected ESLint for this setup because its proposed TypeScript integration did not support the project's compiler version, and rejected Biome as less familiar for handoff (PR #38). oxlint's overlapping `no-unused-vars` rule is disabled in [frontend/.oxlintrc.json](../../frontend/.oxlintrc.json); PR #38 records the reason: TypeScript remains responsible for that check.

**Gate commands.** With the approved dependencies installed and the backend environment active, run these command sequences from the repository root. Each chain stops at its first failure; both must succeed.

```bash
(cd backend && ruff format --check . && ruff check . && python scripts/check_module_docstrings.py && mypy app tests && pytest)
(cd frontend && npm run format:check && npm run lint && npm run typecheck && npm test && npm run build)
```

The commands match [the pull request workflow](../../.github/workflows/pull-request.yml) and [README checks](../../README.md#checks-before-pushing). Backend checks use Python 3.13 in CI; frontend checks use Node.js 24. The gate runs in checking mode, with no automatic fixes or `continue-on-error`. The `backend` and `frontend` jobs are required by the active Protect main ruleset.

**Settling a finding.** Read the rule, location, and affected behavior before changing code. Fix real defects and rerun the same check. A false-positive suppression must be narrow, carry a written reason beside the code or configuration, and receive teammate review. A project-wide rule change needs a reason beside its configuration and an explicit explanation in the PR. Formatting changes belong in a separate commit. Never weaken a check to make it pass without saying so in the pull request.

No analyzer baseline is configured. If the team later introduces one for existing findings, record its counts and debt in section 11; a baseline only shrinks and must not absorb a new finding to make a PR pass. Dependency upgrades are reviewed separately with findings compared before and after.

**Observed gate failure.** [Demo PR #39](https://github.com/olehzu/RevView-OMNI/pull/39), commit `a23f8e8`, deliberately references an undefined `gate_demo_status` in the health response. In [the backend job](https://github.com/olehzu/RevView-OMNI/actions/runs/42266990876/job/128061366391), formatting passed, Ruff reported `F821` at `app/main.py:9:23` and exited 1, and later backend checks were skipped. The frontend passed. GitHub reported the PR as merge-blocked, and the ruleset requires the failed backend check. Keep that PR unmerged for the studio demonstration.

Shown in: [backend/pyproject.toml](../../backend/pyproject.toml), [frontend/package.json](../../frontend/package.json), [frontend/.oxlintrc.json](../../frontend/.oxlintrc.json), and [the workflow](../../.github/workflows/pull-request.yml).

### 8.2.12 Frontend UI conventions

Build Application and gallery views with the React primitives in [`frontend/src/ui/`](../../frontend/src/ui/) and the CSS custom properties in [`tokens.css`](../../frontend/src/ui/tokens.css).
Reuse `Button` for actions, `Alert` for feedback, `Badge` for status text, and `Field` with `TextInput`, `Select`, or `TextArea` for labeled controls.
Use semantic links for navigation and native checkbox, radio, file, and hidden inputs where those controls are needed.
Keep API calls, domain labels, and mappings from workflow status to badge tone in the owning feature.
Reuse semantic color, spacing, border, and focus tokens in feature CSS.
Add a token or shared variant when it serves a reusable purpose and put feature-specific layout in the feature's styles.

The required frontend lint job checks JSX for raw buttons, selects, textareas, and inputs that should use shared primitives.
The rule is defined in [`ui-lint.mjs`](../../frontend/scripts/ui-lint.mjs) and allows native control markup inside `frontend/src/ui/`.
Reviewers verify component choices, token use, accessibility, and layout using the frontend PR criteria.

Before committing, run `npm run lint` from `frontend/` and update the [component gallery](../../frontend/src/gallery/Gallery.tsx) for shared components or variants that changed.
Review the affected screens at desktop and narrow widths, including keyboard operation and visible focus.
For workflows with loading, empty results, errors, disabled actions, or unavailable integration evidence, verify the applicable states and record the evidence or any verification gaps in the PR.

## 9. Architecture Decisions

_Due: the table and one decision at Checkpoint 1; more as they are made._

### 9.1 Architecturally significant requirements

_[Not every requirement shapes the architecture. The **architecturally significant requirements** are the few that do: quality attributes and constraints where a wrong guess costs a redesign, not a bug fix. Functionality can be delivered by many structures; these are what choose among them._

_Your quality goals from section 1.2 are usually the top rows; cite them by identifier and do not explain them again. This table can also hold what is nobody's goal but still forces structure, such as a `CO-*` constraint._

_List three to six, ranked by importance to your client times difficulty to achieve. Reuse the specification's identifiers, never new ones. **At least one row is a `SEC-*` attribute.** Every system your team builds this year holds some personal data, and if no security requirement appears here, that data's protection was never designed; it will be added later, which is where security bugs come from.]_

| Rank | Requirement | Specification handles | Importance × difficulty | Drives |
|---|---|---|---|---|
| 1 | _Payroll data confidential_ | _`SEC-payroll-auth`_ | _High × Medium_ | _`KD-payment-isolated`_ |

### 9.2 Key decisions

_[One entry per key decision (`KD-*`), in the form below; it is what the wider industry calls an architecture decision record (ADR). Checkpoint 1 requires exactly one: **`KD-deployment-shape`**, whether your system ships as one deployable or several, and why. Every team makes this decision, and it is where over-engineering usually shows up first. Add others when you make them; do not invent them to fill the section._

_A decision without a **rejected alternative** is not a decision, it is a description. Name what you did not do and why not, so the next person does not redo the argument._

_A decision that turns out wrong is not deleted or rewritten. Mark it **Superseded by `KD-<new-slug>`** and write the new decision as its own entry, so the reasoning behind both stays readable._

_Decision record:]_

**`KD-deployment-shape`: one application deployable with separate persistent storage.** _Proposed; subject to client validation of hosting and operations._

- **Driving requirements:** `SEC-authenticated-access`; `SI-jira-read`, `SI-svn-read`, `SI-jenkins-read`; `BR-no-student-prod-access`, `BR-review-package-exportable`; `UC-REV-validate-package`, `UC-CLS-close-review`; `BR-sprint-handoff-cadence`, `BR-build-tagging`. These correspond to the evidence, security, integration, and handoff drivers in section 9.1.
- **Context:** The [concept document](../../team-08-revview-omni.pdf), sections 7–8 and 11–13, calls for a unified internal review workspace, preserved audit artifacts, isolated development against real sandbox tools, and incremental client-run production verification. The [2026-09-18 client interview](../requirements/client-meeting/client-interview-2026-09-18.md), sections 7 and 11, identifies five to six daily users and Sumalee as the future maintainer. Largest diff size and review volume remain unresolved (`OI-5`); current evidence does not require independently deployed workflow services.
- **Decision:** Package the Web Interface assets and Python Application together as one versioned release. Serve the browser assets and application API from that deployment, keeping the section 5.2 components as internal modules with explicit responsibilities. The browser remains a runtime container in section 5.1 even though its assets ship with the Application. Persist structured review state in the Review Database and evidence and exports in the Artifact Store, independently of application restarts or replacement; these storage containers are infrastructure dependencies, not additional application releases. Keep identity enforcement and package-readiness validation in the Application, and external-tool access behind Integration Gateway and Notification. Deploy the same release to the isolated sandbox and, by the client software team, inside the production network, changing environment configuration and credentials. Hand off tagged releases with setup and demonstration documentation for incremental verification. Database and storage engines, packaging format, host topology, and approved identity and notification protocols remain to be confirmed.
- **Rejected:** Independently deployed services for preparation, assessment, closure, integrations, and export, or an independently released front end. For the known user population, these add deployment coordination, network failure modes, and consistency work across review state and evidence without an established requirement for independent scaling or release schedules. A browser-only application talking directly to engineering tools is also rejected because it would distribute integration credentials and authoritative validation across untrusted clients.
- **Trade-off:** Workflow components are released and scaled together, and an application outage affects the whole workspace. Large diff generation, exports, or slow external tools can compete with interactive work; representative sandbox workloads must establish whether bounded background execution within the deployment is sufficient before introducing a separate worker. Separate persistent storage still requires backup and restore procedures that keep review records and artifacts consistent. A passing sandbox demonstration does not establish production compatibility, so client verification remains necessary before rollout. Revisit this decision if measured workloads or confirmed hosting constraints require a different deployment shape.

## 10. Quality Requirements

### 10.1 Quality requirements overview

_[Section 9 of your [specification](../requirements/software-requirements-specification.md) is the overview. Link it here; do not copy it.]_

### 10.2 Quality scenarios

_Due: one scenario at Checkpoint 2; one per top-ranked requirement in section 9.1 by Checkpoint 3._

_[A quality attribute says how good; a scenario says how you will know. Each one is: a **source** does a **stimulus** in an **environment**, the system gives a **response**, and a **measure** tells you it worked. The measure cites the specification's attribute for its number; it never introduces one._

_**Verified by** names the test, or the repeatable manual check, that shows the measure holds. Leave it empty until that test exists; an empty cell is an honest "not yet verified".]_

| ID | Source and stimulus | Environment | Response | Measure | Verified by |
|---|---|---|---|---|---|
| _`QS-cross-employee-order-denied`_ | _A signed-on patron requests another patron's order by its ID_ | _Normal operation_ | _Refused before any order data is read_ | _Every such request is refused and returns no order fields (`SEC-employee-own-orders`)_ | _An integration test that signs in as one patron and requests another patron's order_ |

## 11. Risks and Technical Debt

_Due: Checkpoint 2, kept current after._

_[**Technical** risks and debt only. Business risks are `RI-*` in [vision and scope](../requirements/vision-and-scope.md); do not copy them here. Project risks, such as a teammate dropping the course, belong in neither document. Seed this list from the technical `RI-*` items and from any [OPEN-ISSUES.md](../requirements/OPEN-ISSUES.md) entry whose answer could change the architecture._

_A **risk** might happen: an external system you have never called, a client dataset you have never seen. **Debt** has already happened: a shortcut you took on purpose and intend to pay back. Each row says how you would find out, or how you would fix it._

_A risk written as a category ("security", "performance") is not a risk. Write the mechanism: what fails, and what that breaks.]_

| ID | Type | What could go wrong, and what it breaks | Mitigation or fix | Cites |
|---|---|---|---|---|
| `RISK-sandbox-integration-unproven` | Risk | The sandbox Jira, SVN, and Jenkins are not set up yet, and nobody on the team has called any of their interfaces. If one is missing, unstable, or returns data in a different shape than the adapters assume, `UC-REV-assemble-materials` cannot produce a complete package, and the Integration Gateway adapters need redesigning after the workflow code is built on them. | Build the proving slice against the sandbox before any other use case; contract-test each adapter against its sandbox (section 8.2.10); report unavailable evidence explicitly rather than as empty (section 8.2.1). | `RI-integration-failure`, `SI-jira-read`, `SI-svn-read`, `SI-jenkins-read`, `DE-sandbox-self-hosted-svn-jenkins`, `OI-11` |
| `RISK-svn-from-python` | Risk | SVN's native API is C. If the Python bindings cannot list changed files, look up revisions, and generate diffs reliably, the SVN adapter in the Application cannot meet `SI-svn-read` under `CO-backend-language`, and the stack decision would have to be reopened. | In the first days of the proving slice, spike all three operations from Python against the sandbox SVN; if the bindings fall short, try the SVN command-line client wrapped inside the adapter; if both fail, tell Sumalee, who said the stack can change. | `CO-backend-language`, `SI-svn-read`, `OI-22` |
| `RISK-identity-protocol-unknown` | Risk | AppliedAvionics has a sign-on mechanism, but which one and over what protocol is unknown. Until it is, the Identity component cannot be built for real, and `SEC-authenticated-access` cannot be verified against the system users will actually sign on with. | Keep authentication behind the Identity component's interface and develop against a sandbox identity stub; ask AppliedAvionics IT through Sumalee for the mechanism and protocol. | `SEC-authenticated-access`, `SI-identity-provider`, `DE-identity-interface`, `OI-21`, `OI-23` |
| `TD-logs-console-only` | Debt | Logs go only to the console of the process running the Application. Nothing keeps, searches, or alerts on them, so a failure is found only if someone was watching that console, and its lines are lost when the process stops. There is no hosted deployment yet (`KD-deployment-shape`). | When the Application is deployed, send the console stream to the host's log collection and keep it as the client's policy allows (`OI-24`); the format and request ids already support searching by id. | Section 8.2.7, `KD-deployment-shape` |
| `TD-metrics-in-memory` | Debt | `GET /api/v1/metrics` counts requests by status in memory only: the counts reset when the Application restarts, keep no history or latency, and nothing alerts on them, so they show the current run, not a trend. | Add durations and a history, or an endpoint a monitoring tool can scrape, once the deployment and the client's monitoring are known; a monitoring library is a dependency a person must confirm first. | Section 8.2.7, `OI-18` |

## 12. Glossary

_[Domain terms live in your [project glossary](../requirements/project-glossary.md). Link it and add nothing here unless you need an architecture term your team uses in a special sense.]_

---

## Working this document with your agent

_[Delegate: drawing the C4 diagrams in mermaid from your use case list and your specification's interfaces; checking that every use case area has a component and every external system has a component that depends on it; checking that every identifier this document cites exists in the document that owns it; drafting the rejected alternative for a decision you have already made._

_Keep human: the ranking in section 9.1 and every `KD-*`. The decisions are the part of this document your client and the team that inherits this system will hold you to, and they depend on facts about your client that are not in any file._

_**The specific failure to watch for: over-engineering.** Ask an agent for an architecture and it will propose the one it has seen most often in writing, which is built for a company a thousand times your size: microservices, a message queue, Kubernetes, a cache in front of a database that holds ten thousand rows. Every one of those is a real answer to a problem you do not have, and each one adds something that can break at 2 a.m. with nobody to fix it. For every container and every decision the agent proposes, ask which requirement in section 9.1 forces it. If the answer is none, cut it.]_
