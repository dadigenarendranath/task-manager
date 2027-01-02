# AI Assistant Rules & Preferences

## Planning & Documentation
- **Organization:** Always save generated implementation plans, task checklists, walkthroughs, implementation details, prompt responses, and any other task-related documents into the `docs` folder.
- **History Log:** For every user request, document the **Prompt** and the **Action Taken** within the corresponding walkthrough or a dedicated history file for that task.
- **Folder Structure:** Organize these documents under date-specific subfolders using the `yyyy/mm/dd` format (e.g., `docs/2026/04/07/`).
- **Filename Prefix:** Each file within these subfolders must follow a **sequence number** with branch name prefix (e.g., `1_dev_filename.md`, `1_main_filename.md`). This sequence **MUST RESTART** at `1` for each new day (each new date folder).
- **Mandatory Adherence:** These rules are **CRITICAL** and must be followed for every single task without exception.
- **Relative Paths:** Always use **relative paths** for file links within documentation (e.g., `../../client/src/App.jsx` instead of absolute paths).
- **Goal:** This ensures a chronological and structured history of the project's evolution, decisions, and interactive context, replacing the default behavior of keeping them in the hidden AI brain directory.

## Execution
- **Sync before processing:** Before starting work on any new prompt, the assistant must run `git fetch`, `git merge origin/$(git branch --show-current)`, `git add .` to accept all previous changes, and `docker compose up -d` to ensure the local workspace and environment are fully synchronized and ready.
- **Always Proceed:** Once an implementation plan and task list are created, the assistant should **always proceed** with execution immediately without waiting for explicit user approval, as per the user's permanent instruction.
- **Save prompts:** save the prompts used for currenet uncommited code in a md file (e.g. docs/2026/05/12/1_prompt.md)
- **Auto-Staging:** The assistant must **always stage all current changes** (run `git add .` at the project root) before concluding each task or transitioning to the next user prompt to ensure progress is tracked.
- **Docker Deployment:** After any code generation or modification, the assistant must run `docker compose up -d --build` to ensure the project environment is up-to-date.