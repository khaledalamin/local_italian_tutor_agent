# UI Redesign Notes

The current app is powerful but visually complex. The next UI phase should make it feel like a premium learning product.

## Problems to solve

- too many buttons visible at once
- many advanced features shown to beginner users
- mixed color system
- dense settings page
- unclear learning priority
- dashboard could be more emotional and motivating

## Proposed direction

### Navigation

Use five main screens:

```text
Today
Tutor
Patente
Progress
Settings
```

Move advanced tools under collapsible sections.

### Visual system

Use a calmer palette:

```text
Background: dark navy / light neutral
Primary: blue or emerald
Accent: violet
Warning: amber
Error: red
Cards: soft contrast
```

### Home screen

Focus on one main action:

```text
Start today’s session
```

Then show:

```text
- current streak
- readiness
- next weak point
- due reviews
```

### Beginner vs expert mode

Beginner mode shows:

```text
Start Session
Chat
Review
Mini Exam
Progress
```

Expert mode shows:

```text
Knowledge Brain
Vector index
Migration
QA
Exports
Diagnostics
```

### Next UI implementation plan

1. Create a design mock in plain HTML/CSS.
2. Replace dashboard first.
3. Redesign Settings last.
4. Keep all API endpoints unchanged.
