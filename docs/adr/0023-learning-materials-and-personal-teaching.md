# ADR 0023 — One Library and an editable personal teacher

**2026-12-12. Product decisions accepted. Implementation design proposed.** Extends [ADR 0020](0020-learning-state-authorities.md) and [ADR 0014](0014-native-chat-and-conversation-skills.md). See the [full design, implementation steps and L1–L12 checks](../execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md).

## Decision

Use one authorized materials library across native tutoring, study, research and Classroom. Retain the original material as the authority. Enable exact per-conversation source boundaries and switching between strict and supplemented answers. Make every grounded claim traceable to its source.

Build personal teaching from editable educational evidence across subjects with subject-specific adaptation. Learn ordinary supported patterns automatically in personalized learning sessions. Ask before retaining uncertain or sensitive interpretations. Explicit learner corrections and instructions override inferences. Support easy opt-out and review recommendations. Keep optional tone separate from active skills, selected evidence and lesson intent.

## Consequences

The native learning records, permissions and skill authorities in ADR 0020 remain in place. Apply the source and consent rules at retrieval and execution in both engines, including delegated tasks, retries and reopened lessons. Reuse the current frame and native controls. Verify the decision through L1–L12 and all three existing journeys.

The owner has **not decided** whether ordinary chats participate. Leave those chats unchanged until that decision. The proposed controls, storage mapping and test design do not approve schema changes, data migration, external services or publication.
