<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Audit log

Self-audit, 28 December 2026. It is not an independent review.

```mermaid
flowchart LR
    S["Secrets"] --> D["Dependencies"] --> C["Code review"] --> W["Web server"] --> B["Website"] --> E["Economic attacks"]
```

## Secrets and repository
| Check | Result |
|---|---|
| Private keys, recovery phrases, tokens, passwords in any commit | None found (pattern search of the full history) |
| Key, wallet, `.env` or database files ever committed | None |
| Large files | The model, three.js and the whitepaper PDF; all intended |

## Dependencies
`pip-audit`: one finding, [CVE-2026-92786](https://nvd.nist.gov/vuln/detail/CVE-2026-92786) in LightGBM up to
4.7.0. A crafted text model file can write out of bounds during SHAP prediction. No fixed version was
listed. Sunbar loads only its own committed model and never asks for SHAP values. **Do not load a model
file from someone you do not trust.**

## Code review (manual)
Read: protocol, chain, validator, ledger, scoring, bar, inputs, collector, feed, rounds.

| Finding | State |
|---|---|
| Only the owner's main hotkey was excluded from pay; the docs said all of the owner's | Fixed |
| A miner with no model logged a model failure every round | Fixed |
| Unused imports, stale docstring, unpinned versions | Fixed |
| `validator.chain_weights` puts the withheld share on the first registered owner hotkey in alphabetical order | Open; harmless while the owner registers one hotkey |
| The collector and the validator append to the same snapshot folder | Open; a clash only fails one fetch, retried later |

## Web server
| Check | Result |
|---|---|
| Path traversal (`../`, encoded `%2f`), directory listing | 404 |
| `POST` | 501 (read only) |
| Binding | `127.0.0.1` by default |
| Security headers | `nosniff`, frame and referrer policy added |

## Website (Chrome)
| Check | Result |
|---|---|
| Console errors | None |
| Text contrast against the background | No element below 4.5:1; faint inactive steps raised |
| Links and buttons without a name | None |
| Moving content | Pause button added; reduced-motion setting respected |
| Keyboard | Skip link, visible focus, Escape closes the menu |
| Machine with software rendering | 2 frames a second before; now switches to still pictures (64 fps) |

Not checked: a screen reader, real phones, other browsers.

## Economic attacks
See [SECURITY.md](SECURITY.md). The shifted copy (30%) and the part-time shifts are fixed. **A blended copy is still paid about 3%.**

Also fixed: the feed averaged miners' raw numbers, not the corrected forecasts that had been scored.
