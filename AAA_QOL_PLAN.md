# AAA QoL and Menu Feature Plan

## Vision
Deliver a polished, readable, low-friction tactical card RPG loop with strong clarity, fast iteration, and robust accessibility.

## Pillar 1: Usability and Navigation
- Unified settings screen with gameplay, accessibility, audio, and UI controls.
- Clear in-game control hints and context-sensitive prompts.
- Consistent menu hierarchy with reliable back-navigation behavior.
- Save confirmation and automatic save points after meaningful events.

## Pillar 2: Accessibility
- Reduced motion mode.
- Adjustable screen shake intensity.
- UI scale options.
- Optional FPS/performance readout.
- (Planned) Colorblind and high-contrast profile set.
- (Planned) Full key/controller remapping.

## Pillar 3: Combat Clarity
- Faster match pacing profile (separate from overworld pacing).
- Sequenced event animations with explicit timing control.
- Visual and audio feedback for attacks, draws, coin gain, and phase changes.
- Reduced-motion particle scaling for better readability.

## Pillar 4: Overworld Readability
- Slower traversal profile for improved control and scene legibility.
- Stronger atmosphere layers (sun halo, dune parallax, haze).
- Improved HUD with location label, contextual hints, and optional FPS.

## Pillar 5: Audio UX
- Separate music/SFX volume controls.
- Global audio volume propagation across active game states.
- Consistent battle/overworld music volume handoff.

## Pillar 6: Persistence and Safety
- QoL settings persisted in save data.
- Auto-save option after duels.
- Non-blocking fallback behavior for save/audio calls.

## Pillar 7: Advanced Features (Roadmap)
- Replay timeline and event scrubbing.
- Deck analytics and matchup summaries.
- Profile slots and cloud save sync.
- Localization pipeline and subtitle controls.
- Daily quests/live-ops shell.
- Spectator/photo mode.

## Pillar 8: Technical Quality
- Deterministic timing and per-scene speed multipliers.
- Keep animation pacing data-driven via helper utilities.
- Progressive rollout model: implemented / next / planned.
