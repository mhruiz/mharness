# Progress — {{feat_id}}: {{title}}

- One point = **one commit** tagged `[{{feat_id}}/Tnn.p]`. Tick with `mh point done <feat-id>/Tnn.p --red "..."`; hashes are filled by `mh point sync` (also run by `mh task submit|ok`).
- Points added by the verifier carry `(verifier, round N)`. An unchecked point marked `REDO` must be redone.
- Format: `- [ ] Tnn.p description — 🔴 red evidence — commit: \`hash\``

<!-- Built with mharness v0.7.7 -->
