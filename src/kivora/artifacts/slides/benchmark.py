"""Reference decks used as regression fixtures.

They are ordinary input: Markdown a student or the Work agent could write. The
rendering engine must produce the acceptance shape from them — exactly ten
slides, no continuations, no clipping, one editable diagram and one genuine
comparison — without any topic-specific special casing.
"""

from __future__ import annotations

AGENTIC_AI = """# Agentic AI: The Next Evolution in Artificial Intelligence

Subtitle: How systems that plan, act and verify are changing what software can do

## What Agentic AI Is
- An AI system that pursues a goal over many steps instead of answering once
- It plans, calls tools, observes results, and revises its approach
- The loop ends when the goal is met, or the agent reports it cannot continue

## Traditional AI vs Agentic AI
| Traditional AI | Agentic AI |
| Answers the prompt it is given | Pursues a goal across many steps |
| One response, then it stops | Plans, acts, observes, re-plans |
| Cannot touch outside systems | Calls tools and reads what they return |
| Quality judged per answer | Quality judged per completed task |

## Architecture
- Goal parser
- Planner
- Tool router
- Working memory
- Verifier

## The Execution Loop
1. Receive the goal and the available tools
2. Reason about the most useful next action
3. Call one tool with specific arguments
4. Observe the result and update working memory
5. Re-plan when the result contradicts the plan

## Core Components
- **Planner**: turns a goal into an ordered set of steps it can check
- **Tool layer**: typed, permissioned calls into files, search and code
- **Memory**: short-term context plus durable notes across steps
- **Verifier**: checks each result before the loop continues

## A Concrete Example
- Goal: summarize every lecture note for this week
- The planner lists the notes and orders them by date
- The tool layer reads each note and returns its text
- The verifier rejects any summary that cites a note that was not read
- The agent returns one brief with a source line per note

## Where It Applies
- Research assistants that gather and cross-check sources
- Study tools that plan revision and track what is already covered
- Engineering agents that run tests and fix failing ones
- Support agents that resolve requests using account data

## Limitations and Safety
- Agents fail quietly when a tool result is misread, so verification matters
- Long loops amplify small errors, which makes step budgets essential
- Tools need least-privilege scopes and an approval step for writes
- Cost grows with steps, so cheap models need tighter, simpler loops

## Conclusion
- Agentic AI changes the unit of work from an answer to a finished task
- Reliability comes from planning, observation and verification, not scale alone
- The practical measure is completion rate per task, at a price the user accepts
"""
