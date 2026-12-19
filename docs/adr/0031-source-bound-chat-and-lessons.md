# 0031 · Source-bound Chat and saved Classroom lessons

19 December 2026 · Implemented in private candidates for S3-01. Extends [0030](0030-reviewed-passage-generation.md).

## Decision

Use the existing passage review to authorize one of three distinct actions. The learner can get a transient answer or exercise, bind a saved conversation, or create a separate Classroom document. Bind the action to the original source pointer, resolved edition, verified offsets, approved model and recipient. Require fresh review if any input changes. A review of one action cannot authorize another.

### Chat

A chat holds a random handle in existing native preferences. A bounded, process-local gateway map holds the reviewed evidence and authenticated session. An unknown handle keeps the conversation restricted until explicitly disconnected or reviewed again. Restarting cannot silently widen scope. The native marker alone grants no model or file access. Check the recipient, current handle, source identity, edition, access and provider before serving a new question. Preserve General’s explicit empty workspace ID separately from its resolved identity. Never follow a changed resume pointer to a different source.

Prepare scoped text requests before native agent dispatch, suppress automatic hints and send only question and quote to the reviewed model. Exclude tools, memory, partner prompts, history and alternate models. Refuse attachments, replacement turns and incompatible modes. Unrelated conversations continue normally. An exact source extract is rendered as literal text. Only explicit supplemented mode may add separately identified background. Keep native message IDs and streaming lifecycle. Mark both new messages so the account Memory reader can exclude those rows from subsequent snapshots, including after disconnection. Keep older messages and the transcript intact.

### Classroom

Use a constrained generation route for the reviewed passage. The model selects ordered, non-overlapping excerpts and recall terms. The gateway checks them against the original and renders native editable slides with location references and an auto-graded quiz. It writes no executable actions, research prompts, tool calls, prior discussion or learner profile. The existing advanced generator remains available for regular work.

Create a new document through the authenticated owner API, recheck the fresh draft before saving and verify the saved scenes and completion state. Never write the original stage. The native create and save calls are separate and have no combined transaction. A lost response can leave a draft. Warn the learner to check Classroom before retrying and never delete a potentially edited document.

## Boundary

The guarantee covers these explicit generation paths. It does not extend to an unrelated Classroom discussion, a subsequently edited course, a background worker launched without the adapter, an automatic multi-document analysis or unrestricted tools. Retain the source-only path until each additional consumer can prove the same boundary. A matching quotation proves textual origin. Relevance and completeness need further assessment. See [Work 3A](../execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#source-bound-chat-and-saved-lessons--19-december-2026) for the remaining acceptance work.
