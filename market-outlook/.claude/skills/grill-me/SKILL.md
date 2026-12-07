---
name: grill-me
description: A relentless interview to sharpen a plan or design before any planning or code, which also writes docs (ADRs and a glossary) as it goes. Use whenever a requirement, parameter, or edge case is less than fully certain, or when the user says "grill me".
---

Interview the user until every unknown in the plan or design is resolved. Do not write a plan or code until this is done.

## Process

### 1. List the unknowns
Read the request and any related code or docs. Write down every requirement, parameter, constraint, and edge case that is not fully certain: scope, inputs and outputs, data shapes, error handling, performance, platforms, dependencies, security, testing, and what "done" means.

### 2. Ask, in rounds
- Use the AskUserQuestion tool, up to 4 questions per round, most important first.
- Give concrete options and mark the one you recommend, so the user can answer fast.
- Each answer usually raises new questions. Follow them: ask "what happens when…" about limits, empty or bad input, failures, and conflicts between answers.
- Don't ask about what you can find out yourself from the code or docs. Look it up instead.
- If the user can't answer a technical question, mark it for the `research` skill rather than guessing.

### 3. Domain modeling
As terms come up, pin down what each one means. When two words are used for the same thing, or one word for two things, ask which is meant.

### 4. Write docs as you go
Save them where the repo keeps such docs; if it has none, use `docs/`.
- **Glossary** (`docs/glossary.md`): one entry per domain term, with its agreed meaning.
- **ADRs** (`docs/adr/NNNN-short-title.md`): one per real decision (a choice between options with trade-offs). Each has Context, Decision, Options considered, and Consequences.

### 5. Finish
Stop when no unknown is left that would change the plan. Give the user a short summary of the decisions, any open items handed to research, and the paths of the docs written. Then planning can begin.
