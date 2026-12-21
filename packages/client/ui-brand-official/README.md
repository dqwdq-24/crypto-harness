---
description: "Crypto Harness sidebar branding, welcome mark, and decorative home backdrop for the Web client."
kind: "package-reference"
---

# @deepseek-ai/dsh-client-ui-brand-official

English | [中文](README.zh.md)

## Summary

The shipped Web and Desktop compositions load this package by default. It presents the Crypto Harness logo mark and product name in the sidebar and paints a subtle decorative backdrop on the blank home without changing interface typography.

All client build profiles receive the same branding. The package occupies existing brand slots and adds no model requests, settings, or separately installed bundle.

## Table of Contents

- [Use this package](#use-this-package)
- [Understand the implementation](#understand-the-implementation)
- [Further Exploration](#further-exploration)
- [Model Experience](#model-experience)
- [Known Limitations and Deferred Work](#known-limitations-and-deferred-work)

-----

<a id="use-this-package"></a>
## Use this package

The shipped Web and Desktop compositions already mount this package. No configuration selects its branding, and `DSH_CLIENT_BUILD_PROFILE` does not gate the sidebar or home artwork.

The sidebar renders the supplied `crypto-logo-white.jpg` ring mark cropped to its logo beside the readable name “Crypto Harness”. The blank home renders the same mark beside its headline and paints only a low-contrast decorative lattice behind the content.

The home motif is static, theme-aware, noninteractive, and hidden from assistive technology. It stays inside narrow viewports and is removed whenever the blank home is replaced by a Session.

### Replacing the brand

A deployment with its own identity leaves this package out and composes another package that occupies `sidebar.brand.mark`, `sidebar.brand.name`, `conversation.hero.brand.mark`, and `conversation.hero.frame`. Occupying the declared slots is the only composition route.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

The browser half registers all four occupants through declaration-aware `ctx.slots.inject()` calls. Registrations wait for their declaring slots, withdraw atomically during teardown, and therefore work regardless of activation order or HMR.

The package-local logo file is a copy of the canonical `assets/crypto-logo-white.jpg`; derived icons under `assets/brand/` come from the same source. The motif uses theme contrast tokens and a decorative lattice for both schemes; it owns no canvas, observers, timers, or input handlers. The Host half is an inert Loader seat.

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [ui-sidebar](../ui-sidebar/README.md) — declares and sizes the sidebar brand slots.
- [ui-conversation](../ui-conversation/README.md) — declares the welcome mark and frame layer.
- [Web client architecture](../../../docs/subsystems/web-client.md) — explains browser plugin composition.

-----

<a id="model-experience"></a>
## Model Experience

None, as this package contributes browser presentation only.

#### KV Cache effect

None; this package neither assembles nor sends a provider request.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- The home backdrop is decorative only and carries no wordmark image; compact navigation shows the logo mark and product name.

### Dev Note

None.
