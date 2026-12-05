---
name: "Nirbhor (নির্ভর) Design System"
description: "A warm, trustworthy, accessible hybrid voice-and-visual design system for Bangladesh's domestic worker hiring platform."
---

## Overview

Nirbhor (নির্ভর) is a modern, minimalist, and trustworthy web application connecting domestic workers in Bangladesh with households. The visual language balances startup clarity with warm human accessibility: clean white and soft mint-tinted surfaces, deep emerald green primary actions, dark navy typography for effortless legibility, and subtle sky-blue accents for voice-assistant and verification cues. Every interaction is designed for dual-mode usability—equally clear for workers with limited literacy using voice and visual cues, and for customers or admins navigating with keyboard and mouse.

## Colors

The palette centers on a calm, trustworthy emerald green primary paired with light mint secondary containers and a subtle blue tertiary accent for voice states and identity verification badges. Dark navy charcoal (`#111C2D`) replaces harsh pure black for comfortable reading in both Bengali and English.

- **Primary:** Deep emerald green (`#006037` light, `#80D9A1` dark) for primary actions, active states, and brand trust.
- **Secondary:** Soft mint-sage (`#D8E6DE` container) for calm secondary backgrounds, category pills, and gentle surface grouping.
- **Tertiary:** Trust blue (`#005787` / `#1F70A6`) reserved for voice-assistant active states, microphone prompts, and NID verification badges.
- **Status:** Semantic success, warning, and error colors communicate verification, payment, and SOS emergency states clearly alongside icons and Bengali labels.

```yaml
colors:
  success: "#15803D"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#14532D"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  voice-active: "#1D6FA5"
  voice-pulse: "#E7F2FF"
  soft-green-bg: "#E6F4EC"
  light:
    primary: "#006037"
    on-primary: "#FFFFFF"
    primary-container: "#1B7A4B"
    on-primary-container: "#FFFFFF"
    secondary: "#54615B"
    on-secondary: "#FFFFFF"
    secondary-container: "#D8E6DE"
    on-secondary-container: "#121E19"
    tertiary: "#005787"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#E7F2FF"
    on-tertiary-container: "#001D32"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F8FAF9"
    on-background: "#111C2D"
    surface: "#FFFFFF"
    surface-dim: "#E6ECE9"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F3F7F5"
    surface-container: "#EBF2EE"
    surface-container-high: "#E2ECE7"
    surface-container-highest: "#D8E6DE"
    on-surface: "#111C2D"
    surface-variant: "#DAE5DA"
    on-surface-variant: "#3F4941"
    outline: "#6F7A70"
    outline-variant: "#BEC9BE"
    inverse-surface: "#263143"
    inverse-on-surface: "#ECF1FF"
    inverse-primary: "#80D9A1"
  dark:
    primary: "#80D9A1"
    on-primary: "#00391E"
    primary-container: "#1B7A4B"
    on-primary-container: "#ACFFC8"
    secondary: "#BCCAC2"
    on-secondary: "#27332E"
    secondary-container: "#3D4A44"
    on-secondary-container: "#E6F4EC"
    tertiary: "#94CCFF"
    on-tertiary: "#003352"
    tertiary-container: "#1F70A6"
    on-tertiary-container: "#E0EEFF"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#081425"
    on-background: "#D8E3FB"
    surface: "#0F1B2D"
    surface-dim: "#081425"
    surface-bright: "#2F3A4C"
    surface-container-lowest: "#040E1F"
    surface-container-low: "#111C2D"
    surface-container: "#152031"
    surface-container-high: "#1F2A3C"
    surface-container-highest: "#2A3548"
    on-surface: "#D8E3FB"
    surface-variant: "#3F4941"
    on-surface-variant: "#BEC9BE"
    outline: "#88948A"
    outline-variant: "#3F4941"
    inverse-surface: "#D8E3FB"
    inverse-on-surface: "#263143"
    inverse-primary: "#006D3F"
```

## Typography

Typography pairs **Red Hat Text** for clear, approachable headings with **Instrument Sans** for clean UI body copy and **Spline Sans Mono** for transaction IDs, phone digits, and verification codes. Bengali script renders cleanly alongside these Latin families using **Hind Siliguri** loaded as a companion webfont. Minimum body text stays legible on budget Android smartphones, and every headline above `32px` defines an explicit `-mobile` counterpart.

```yaml
typography:
  display-lg:
    fontFamily: "Red Hat Text"
    fontSize: 40px
    fontWeight: 700
    lineHeight: 48px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Red Hat Text"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Red Hat Text"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 40px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Red Hat Text"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: 0px
  headline-sm:
    fontFamily: "Red Hat Text"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Instrument Sans"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.3px
  mono-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
```

## Layout & Spacing

Mobile-first worker screens use a single-column fluid layout (`390px` base) with generous touch targets (minimum `48px` height) and bottom navigation. Customer and Admin desktop interfaces expand to a `1280px` max-width container with a 12-column grid (or persistent `260px` sidebar for Admin). Spacing follows a strict `4px` / `8px` rhythm.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 16px
```

## Elevation & Depth

Cards and interactive surfaces rely primarily on clean tonal contrast (`surface` `#FFFFFF` over `background` `#F8FAF9` and `surface-container-low` `#F3F7F5`) paired with subtle `1px` `outline-variant` borders and soft, low-opacity ambient shadows (`0 2px 10px rgba(17, 28, 45, 0.05)`) for floating voice buttons and primary action cards. No heavy drop shadows or glassmorphism blurs.

## Shapes

Friendly, approachable rounded corners soften every touch target and card container. Primary buttons and voice pills use `full` pill radii or `lg` (`16px`) for large action cards, while nested badges step down to `md` (`12px`) or `sm` (`8px`).

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion provides immediate tactile feedback for voice activation and button taps without distracting animations. Voice listening states use gentle opacity/scale transitions, while page cards enter smoothly. Honour `prefers-reduced-motion` across all transitions.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 240ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 160ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Default Language & Tone:** Default to natural, everyday Bangladeshi Bengali (বাংলা), paired with a prominent `বাংলা | English` switcher on every screen. Keep sentences short, warm, and respectful ("আপনার মোবাইল নম্বরটি বলুন", "কাজ খুঁজুন").
- **Dual-Mode Clarity:** Every voice prompt has a matching visual label and icon. Never force voice input; always show keyboard/tap alternatives.
- **Currency & Numbers:** Always use Bangladeshi Taka (`৳`) with `tabular-nums` (e.g., `৳ ৪৫০/ঘণ্টা`, `৳ ১২,০০০/মাস`).
- **Action Labels:** Use clear, outcome-driven Bengali verbs (`লগইন করুন`, `গ্রহণ করুন`, `বুকিং নিশ্চিত করুন`, `জরুরি সাহায্য`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
