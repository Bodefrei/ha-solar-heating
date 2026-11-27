# Project Instructions

## Language

- Write source code, identifiers, comments, documentation, and default user-facing strings in English.
- Localize all user-facing integration text through Home Assistant's translation system. English and German are the initial supported languages; update both translations whenever user-facing strings are added.
- Keep chat responses in the language used by the user unless asked otherwise.

## Code and Maintainability

- Optimize for code that is easy to understand and maintain, including by AI agents working with the repository.
- Prefer straightforward, compact solutions. Avoid cleverness, unnecessary abstractions, indirection, and modularization that do not solve a real problem.
- Keep related behavior close together and follow established repository patterns.
- Use clear names and make behavior explicit rather than relying on hidden conventions or unnecessary framework machinery.
- Add comments only when they explain non-obvious intent or constraints. Do not narrate code that is already clear.
- Add validation, error handling, and tests where they address a realistic risk or requirement. Avoid redundant checks, defensive code for implausible cases, and tests that only restate implementation details.
- Preserve existing behavior unless a change is part of the request. Update documentation when it is directly affected.

## Repository Context

- Inspect the existing code and documentation before making assumptions about Home Assistant integrations, entities, automations, hardware, or project structure.
- Do not introduce dependencies or new architectural patterns without a concrete need.
- Run the smallest relevant checks for each change and report checks that could not be run.
