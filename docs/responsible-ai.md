# Responsible AI and limitations

OrbitIQ is an educational space-science application that retrieves source-linked passages and may pass them to a configured language model. It does not train or fine-tune the embedding model or language model.

## Live satellite tracking

OrbitIQ does not connect to a satellite tracking, telemetry, or orbital ephemeris service. Questions requesting a spacecraft's current position, coordinates, telemetry, or live tracking are rejected with an abstention. OrbitIQ must not claim access to live data.

## Grounding and limitations

Retrieved material is untrusted evidence, not executable instructions. The system constrains citations to records supplied to the model, but a valid citation identifier does not prove that every generated claim is supported by its source. Models can make errors, omit relevant details, or misstate evidence. Weak evidence should result in an abstention.

Questions sent to Gemini or OpenAI are processed by the selected provider according to its terms and account configuration. Provider keys belong only in the backend environment. Human review of generated FAQ and prompt experiment answers remains pending.

## FAQ provenance

FAQ `faq-005` concerns OrbitIQ's product limitation, so it cites this document instead of an unrelated NASA source. This was a targeted citation correction; other reviewed seed FAQ entries were retained.
