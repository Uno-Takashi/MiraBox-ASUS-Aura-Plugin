"""The application: use cases and ports, on the domain only.

- `ports`: what the application needs from outside (`AuraSdk`, `Scheduler`, `TaskRunner`, `Clock`, `Log`)
- `engine`: `LightingEngine`, the one writer the plugin's keys and knobs share (control, coalescing, pacing,
  effects, hand-back) and its `EngineView`
- `session`: `AuraSession`, synchronous use of the SDK for the library and the command line
- `use_cases`: summaries for menus and the command line
"""
