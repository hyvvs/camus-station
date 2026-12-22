# 0078 · Private review cards, skill launchers and study pages

22 December 2026 · Accepted for private candidate testing · Work 4, S5-01 with partial S5-02 and S5-03. Extends [0077](0077-linked-questions-and-generated-work.md).

## Scope and permissions

Only the verified Socratic starter may request a review card. First allow one private Partner destination in Skills or Settings. The web Partner, Telegram, Slack and Mattermost each have their own **Allow cards** decision. This grants one operation on that destination. **Make a private review card** is off by default and mutually exclusive with **Save answer in Skills** in the message launcher.

The activation, owner, channel, worker, parent approval and decision revision bind the selection. The channel event must still match its linked actor and private conversation. Only the completed answer may be written. The writer has no file path, shelf reader or general editing API. The encrypted store keys the write by owner, selection and run. Replaying a delivery cannot replace an existing card or revive a removed copy. Withdrawal stops future writes. Reauthorizing a destination leaves the old selection invalid. Existing private cards stay under the learner's control.

## A form attached to a reviewed skill

Place an optional `skill.ui.json` beside `SKILL.md` in the imported package. A minimal example follows.

```json
{
  "commands": [{
    "name": "review",
    "label": "Review chapter",
    "fields": [
      {"name":"chapter", "label":"Chapter", "type":"number", "required":true},
      {"name":"focus", "label":"Focus", "type":"choice", "options":["Practice","Review"]}
    ]
  }]
}
```

The launcher accepts 1–8 commands with 0–6 fields each and at most 8 KiB of JSON. Names are unique lowercase identifiers with letters, digits and hyphens, beginning with a letter. Fields hold short text, integers from 1 to 9999 or a choice from at most 12 labels. Unknown properties, repeated keys, malformed data or executable dependencies keep the package out of this instruction-only path. The file is covered by the package version and its review.

In General, choose the reviewed package in Skills, then **Use in Chat** or **Use in Classroom**. Choose **Review chapter**, 4 and Practice, or enter `/review --chapter 4 --focus Practice` as a plain question. Both give the same visible draft. The launcher checks the current pin before adding it. Only the native selection and ordinary question text enter the draft. No command execution, permission changes or automatic send. A package without a form keeps the existing question and study options.

## History and ownership

**Session and output history** requests current personal catalogs on expansion. It merges Chat with bound skill chats by session identity and lists Classroom runs, lessons and notebooks. Browse earlier chats in pages of 32. Show a run's lesson only when the current lesson list independently supplies that stage. A missing catalog is reported separately. Opening a conversation reads visible assistant replies and derives eligible generated links from them. Tool records, hidden or failed messages and other workspaces stay outside this view.

**Saved versions and outputs** searches saved labels and types and can load all earlier pages. **Save full trial** explicitly retains instructions, question, engine, provider, model and answer. Answer-only saving remains independent. Removing a copy uses its current revision. Removing a link leaves the native original intact. Run, lesson, notebook and skill chat links resolve through the current catalog. Generated pages and files require the original visible message and matching attachment or fenced page. No bulk import, migration or automatic transcript archive.

## Interactive pages

The text preview is the default. **Open interactive page** reconstructs bounded study content from an inert template, with native controls, choices, tables, disclosure blocks and a response area. Text from review cards is always escaped. The viewer omits source programs, styles, remote resources, event attributes, form submission and navigation. Source download remains available. The frame uses an opaque origin, no referrer and a restrictive local policy. Only Camus controls may run. Switching page theme preserves input.

Reply and copy proposals are limited to 1,500 characters. The parent checks the frame window, opaque origin, fresh capability, action and exact fields. The learner can edit or dismiss a proposal. Copy requires a separate click. For a linked page, Camus reopens the original and compares the content before offering a reply to that chat. A card offers a new Chat draft. The invitation expires, stays in this tab and requires **Add reply to draft** in the matching General conversation. Existing draft text is preserved. No message is sent. No page content travels in the address.

## Limits

This covers personal General history for available originals and explicitly saved outputs. Missing native provenance, other workspace publications and external channel archives cannot be reconstructed from a title. Active third-party code, networked pages, other privileged tools, full native command discovery and automatic page generation remain separate tasks. Keep the existing private runner, dependency and distribution gates. Synthetic fixtures do not authorize a live channel, installation or public release.
