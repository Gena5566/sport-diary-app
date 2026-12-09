# AI Coach chat

The authenticated chat is available at `/chat`. Users must configure their own
Gemini API key in the account's Connections section. Chat messages, summaries,
and conversations are scoped to the signed-in user.

## Context and memory

Each request combines the athlete profile, recent workouts, sleep and health
metrics, current conversation summary, up to three relevant summaries from
other conversations, and the 20 most recent messages in the current conversation.
The complete conversation is stored in SQLite until retention cleanup removes
older messages already covered by a saved summary; the full history is not sent
to Gemini on every request.

When a conversation has more than 50 unsummarized messages, the oldest 30 are
summarized and the summary is stored on the conversation before any messages can
be removed. Cross-conversation memories are retrieved by matching words from the
new message against stored summaries. This local keyword retrieval requires no
vector database or additional service.

## Retention

The per-user limit is 10,000 chat messages. When a new turn would exceed the
limit, the service first deletes messages already covered by a saved summary,
while retaining the latest 100 messages in each conversation. If needed, it
summarizes old conversations before deleting their covered messages. If the
limit still cannot be met safely, the API refuses the new turn rather than
discarding unsummarized history. Users can delete an individual conversation
from the chat sidebar; deletion removes that conversation and its messages.

SQLite reuses pages freed by deleted rows. The cleanup does not run `VACUUM`,
which would require a database-wide rewrite and can interfere with a live
application.

## Database migration

Apply the new conversation and message tables with:

```sh
alembic upgrade head
```

The migration adds `coach_conversations` and `coach_chat_messages`.
