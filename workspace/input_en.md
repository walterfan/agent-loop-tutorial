# The Agent Loop

An AI agent is not a single question-and-answer. It is a loop.

The model **thinks** about what to do next, takes an **action** by calling a tool,
**observes** the result, and then thinks again — repeating until the task is done.

## Why a loop?

Real tasks rarely fit in one shot. Reading a file, transforming it, and writing
it back are three separate steps. Each step produces information the next step
depends on. A loop lets the model react to what actually happened, instead of
guessing everything up front.

## The four moving parts

1. **Reasoning** — deciding the next action.
2. **Tools** — the hands that touch the world.
3. **Memory** — remembering what has happened so far.
4. **Acceptance** — verifying the task is truly finished.

The loop itself is easy. Making it trustworthy is the hard part.
