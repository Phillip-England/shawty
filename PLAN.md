# Shawty UI Redesign Plan

## Design Philosophy

**Theme:** Dark glass morphism with sinister undertones
**Core Principles:**
- Minimalism over decoration
- Practicality over aesthetics (but both when possible)
- Sharp contrasts to draw attention to key actions
- Glass/frosted effects for depth and modernity
- Evil elegance through color and subtle details

---

## Color Palette

### Base Colors (The Void)
```css
--void-black: #0a0a0b;           /* True background - the abyss */
--obsidian: #121215;             /* Primary surfaces */
--onyx: #1a1a1f;                 /* Elevated surfaces */
--smoke: #252529;                /* Borders, subtle divisions */
```

### Glass Colors (The Frost)
```css
--glass-bg: rgba(255, 255, 255, 0.03);      /* Glass panel background */
--glass-border: rgba(255, 255, 255, 0.08);  /* Glass panel borders */
--glass-hover: rgba(255, 255, 255, 0.06);   /* Glass hover state */
--glass-glow: rgba(255, 255, 255, 0.02);    /* Subtle inner glow */
```

### Accent Colors (The Blood)
```css
--crimson: #dc2626;              /* Primary accent - danger, power */
--crimson-glow: rgba(220, 38, 38, 0.15);   /* Crimson ambient glow */
--crimson-bright: #ef4444;       /* Hover states */
--ember: #f97316;                /* Secondary accent - warnings */
```

### Text Colors (The Whispers)
```css
--text-bright: #fafafa;          /* Primary text - high contrast */
--text-muted: #71717a;           /* Secondary text */
--text-ghost: #3f3f46;           /* Disabled/placeholder text */
```

### Functional Colors
```css
--success: #22c55e;              /* Completions, confirmations */
--success-glow: rgba(34, 197, 94, 0.15);
```

---

## Typography

### Font Stack
```css
font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
```

### Scale
- **Display (Logo):** 1.5rem, weight 800, letter-spacing -0.02em
- **Headings (h2):** 1.25rem, weight 600, letter-spacing -0.01em
- **Subheadings (h3):** 1rem, weight 600
- **Body:** 0.875rem, weight 400
- **Small/Meta:** 0.75rem, weight 500, uppercase, letter-spacing 0.05em

---

## Component Redesign

### 1. Header
**Current:** Simple flex header with logo and subtitle
**New Design:**
- Fixed position, full width
- Ultra-thin (48px height)
- Glass background with subtle blur: `backdrop-filter: blur(12px)`
- Bottom border: 1px with crimson gradient fade
- Logo: Bold, white, with subtle crimson text-shadow on hover
- Remove subtitle - let the logo speak alone (minimalism)

```
┌─────────────────────────────────────────────────────────────┐
│  SHAWTY                                                     │
└─────────────────────────────────────────────────────────────┘
   ↑ crimson underline glow on hover
```

### 2. Movie Cards (Grid View)
**Current:** Solid colored cards with rounded corners
**New Design:**
- Glass panels: transparent with blur
- Sharp corners (border-radius: 2px) - angular = menacing
- Thin border (1px) that glows crimson on hover
- No background color - just glass effect
- Hover: subtle upward transform + crimson border glow
- Scene count displayed as small mono number in corner

```
┌──────────────────────────────────┐
│                              03  │  ← scene count, mono font
│  Movie Title                     │
│  ─────────────────               │  ← thin crimson accent line
│                                  │
└──────────────────────────────────┘
```

### 3. Settings Panel
**Current:** Solid background panel with grid layout
**New Design:**
- Completely borderless - just a subtle glass surface
- Settings in a single horizontal row (not grid)
- Each setting is a minimal "pill" shape
- Labels above inputs, ultra-small uppercase
- Sliders: thin track (2px), crimson fill, no thumb - just the line
- Selects: no border until focus, then thin crimson underline

```
┌─────────────────────────────────────────────────────────────┐
│  BACKGROUND          VOLUME              SUBTITLES          │
│  ▣ track.mp3 ✕      ═══════●═══         ▼ Bottom           │
└─────────────────────────────────────────────────────────────┘
```

### 4. Scene Cards
**Current:** Expandable cards with solid headers
**New Design:**
- Collapsed: Single line, no visible borders
- Just text "Scene 0" with image count, and a subtle "+" icon to expand
- Expanded: Glass panel slides down smoothly
- Sharp top edge, content fades in
- Script textarea: no border, just a subtle background shift
- Delete button: just an "×" that turns crimson on hover

**Collapsed:**
```
  Scene 0                                    3 images    +
──────────────────────────────────────────────────────────────
```

**Expanded:**
```
  Scene 0                                    3 images    −
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  SCRIPT                                                     │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ The narration text goes here...                     │   │
│  │                                                     │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  IMAGES                                                     │
│  ┌────┐ ┌────┐ ┌────┐  ┌╌╌╌╌╌╌╌╌┐                        │
│  │    │ │    │ │    │  ┊  DROP  ┊                        │
│  │    │ │    │ │    │  ┊        ┊                        │
│  └────┘ └────┘ └────┘  └╌╌╌╌╌╌╌╌┘                        │
│                                                      ✕     │
└─────────────────────────────────────────────────────────────┘
```

### 5. Image Thumbnails
**Current:** Rounded corners with delete button on hover
**New Design:**
- Sharp corners (2px radius)
- On hover: crimson border glow, slight scale
- Delete: small "×" in top-right, only visible on hover
- Subtle vignette overlay to add depth

### 6. Dropzone
**Current:** Dashed border box
**New Design:**
- No visible border in default state
- Just centered ghost text: "DROP"
- On dragover: thin crimson dashed border fades in
- Entire zone has subtle pulse animation when active

### 7. Buttons
**Current:** Solid colored with rounded corners
**New Design:**

**Primary (Generate, Create):**
- Solid crimson background
- Sharp corners (2px)
- Uppercase, letter-spaced text
- Hover: brighter crimson + subtle glow shadow

**Secondary (Back, Cancel):**
- Transparent with thin border
- Border color: smoke
- Hover: border becomes glass-border (lighter)

**Danger (Delete):**
- Ghost button - just text
- Text turns crimson on hover
- No background ever

**Success (Download):**
- Solid success green
- Same sharp corners as primary

### 8. Modals
**Current:** Centered card with solid background
**New Design:**
- Full-screen backdrop with heavy blur (20px)
- Modal itself: glass panel with sharp corners
- Thin crimson accent line at top edge
- Content centered, generous whitespace
- Close via clicking backdrop (no visible close button)

```
╔═══════════════════════════════════════════════════════════════╗
║  ▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔  ← crimson accent line         ║
║                                                               ║
║                     CREATE NEW MOVIE                          ║
║                                                               ║
║        ┌─────────────────────────────────────┐               ║
║        │ Movie name                          │               ║
║        └─────────────────────────────────────┘               ║
║                                                               ║
║                              CANCEL     CREATE                ║
║                                                               ║
╚═══════════════════════════════════════════════════════════════╝
```

### 9. Progress Modal (Generation)
**Current:** Standard modal with progress bar
**New Design:**
- Same glass modal treatment
- Progress bar: thin (4px), crimson fill with glow
- Percentage: large mono display (like a countdown)
- Status text: small, muted, below percentage
- On complete: bar turns green, "COMPLETE" appears

```
║                                                               ║
║                           73%                                 ║
║        ════════════════════════░░░░░░░░░░                    ║
║                                                               ║
║                   Scene 2: Creating video...                  ║
║                                                               ║
```

### 10. Form Inputs
**Current:** Bordered inputs with accent on focus
**New Design:**

**Text inputs:**
- No visible border by default
- Subtle background (onyx)
- Focus: thin crimson underline slides in from left
- Placeholder: ghost color, disappears on focus

**Range sliders:**
- Ultra-thin track (2px)
- Track color: smoke
- Fill color: crimson
- No visible thumb - just the fill line
- Value displayed inline next to label

**Select dropdowns:**
- Same treatment as text inputs
- Custom dropdown arrow (simple chevron)
- Options panel: glass effect

---

## Animations & Transitions

### Timing
- **Instant feedback:** 100ms (hover states)
- **Smooth transitions:** 200ms (expansions, slides)
- **Emphasis:** 300ms (modal entry, progress)

### Easing
- **Standard:** cubic-bezier(0.4, 0, 0.2, 1)
- **Enter:** cubic-bezier(0, 0, 0.2, 1)
- **Exit:** cubic-bezier(0.4, 0, 1, 1)

### Key Animations
1. **Scene expand:** Height grows, content fades in (staggered)
2. **Modal enter:** Backdrop fades, modal scales from 0.95 to 1
3. **Button hover:** Background brightens, subtle box-shadow appears
4. **Card hover:** translateY(-2px), border glow
5. **Progress fill:** Smooth width transition with subtle pulse at end

---

## Layout Changes

### Header
- Fixed position, z-index 100
- Body gets padding-top to compensate

### Main Content
- Max-width: 1000px (tighter, more focused)
- Increased vertical spacing between sections
- Remove horizontal padding on mobile

### Grid
- Movie cards: 3 columns max, then 2, then 1
- Gap: 1rem (tighter than current)

---

## Implementation Order

### Phase 1: Foundation
1. Update CSS custom properties with new palette
2. Add glass utility classes
3. Update base typography
4. Add Inter font import

### Phase 2: Structure
5. Redesign header (fixed, minimal)
6. Update button styles (all variants)
7. Update form inputs (text, select, range)

### Phase 3: Components
8. Redesign movie cards
9. Redesign scene cards (collapsed/expanded)
10. Update settings panel layout
11. Redesign modals

### Phase 4: Polish
12. Add hover effects and transitions
13. Add focus states for accessibility
14. Test on mobile viewports
15. Final color/contrast adjustments

---

## Files to Modify

1. **`/shawty/web/static/css/app.css`** - Complete rewrite
2. **`/shawty/web/templates/index.html`** - Structural changes:
   - Remove subtitle from header
   - Adjust class names for new components
   - Add wrapper divs for glass effects where needed

---

## Notes

- **Accessibility:** Ensure contrast ratios meet WCAG AA (4.5:1 for text)
- **Performance:** Use `will-change` sparingly, only for animated elements
- **Browser support:** Glass effects degrade gracefully (solid bg fallback)
- **Dark mode:** This IS dark mode - no light variant planned

The evil is in the details: the sharp corners that feel like they could cut, the crimson that pulses like a heartbeat, the void-black that swallows light. But it remains practical - every element serves a purpose, every interaction is clear.
