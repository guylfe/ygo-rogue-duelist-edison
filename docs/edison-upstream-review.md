# Thronior v0.2.49 review for Edison v0.2.52

The [published release](https://github.com/Thronior/ygo-rogue-duelist/releases/tag/v0.2.49) names
v0.2.49, while its tag resolves to `6be1f10cca80f86acbed0fdc8cdcc08d522f267d` with source version 0.2.48.
The next commit, [the v0.2.49 release source](https://github.com/Thronior/ygo-rogue-duelist/commit/20e0c830baae26555f4763256ce0994e12c22893),
contains the code corresponding to the release notes. Edison reviewed the tagged changes
and the [release-source diff](https://github.com/Thronior/ygo-rogue-duelist/compare/6be1f10cca80f86acbed0fdc8cdcc08d522f267d...20e0c830baae26555f4763256ce0994e12c22893).
The detector retains the actual tag commit as its ancestry baseline. The source commit
records where the selected imports came from.

| Release feature | Edison disposition |
| --- | --- |
| One Activate action and a list of live effects | Integrated for card activations and same-card chains. The chooser preserves the original engine response for each option. It supports randomized and granted effects. Equipped Unions also handle Edison's older card text. |
| Several Special Summon procedures | Integrated where the engine offers multiple procedures for a card. The prompt explains each procedure and source. |
| Endless Mode | Adopted the title and button wording for the existing post-campaign path. Edison's champion duel and loop rules stay in effect. |
| Stacked Options and Log | Integrated direct access at the corner of the duel. |
| Dueling Engine deck access | Integrated read-only access from the route and shop. The Deck Assembler variant retains its editable view. |
| Notch Space | Integrated in Display and saved locally. Existing saves start with safe-area spacing enabled. |
| Attribute Transplant relic names | Integrated with existing relic IDs. |
| LEVEL UP | The starting-hand grant already worked in Edison solo by including the card in the prepared deck. Integrated the fallback for eligible duels that lack a copy. |
| Locked relic purchases | Integrated lock removal on purchase, including consumable pickers. |
| Glass Shard | Integrated Shadow Relic classification in Collection and device statistics. Its existing split effect text is retained. |
| Plant Food Chain and hidden chain timing | Integrated the battle timing rule and recovery for a hidden window left pending in solo play. |
| Vagabond and Ethan Shark Tier 1 | Deferred. Their upstream tier placement does not map to Edison's curated act and returning-opponent schedules. Both require an act assignment and deck legality review. |
| Tag saves, Tag progress bar, cloud uploads and Shadow Betting | Deferred. Tag and cloud services are disabled in Edison. Shadow Betting also depends on a mode and runtime integration absent from Edison. |
| Free Duels relic inspection | Deferred with Free Duels, which is absent from Edison. |
| New fusions and relic weights | Deferred. The fusion recipes, Lua effects, and weights are coupled to relics and stock generation outside Edison's current rule set. |
| Randomized card translation and artwork text | Deferred. The translation corpus and rendering rely on upstream randomizer and generator changes. Edison uses its own existing randomizer. |
| Opponent relic previews | Deferred. Upstream refreshes a guaranteed shop-relic flow absent from Edison's route rewards. |
| CPU strategy and mobile celebration fixes | Deferred. The upstream CPU changes depend on different engine tracking and card policies. The celebration change depends on the upstream duel animation layout. |
| Earlier tagged search, deck policy and storage groups | No blanket patch. Edison already carries the v0.2.41 translated search and quota-recovery work. Later tagged diffs include different deck eligibility, search and web storage recovery behavior, which were outside this v0.2.49 feature import. |

## Booster regressions

The v0.2.47 candidate requested generic odds for a personal purchase. A seeded
Act I shop for Zane Truesdale drew Cyberdark Keel (3019642), a curated early
exception absent from the generic pack. The test now calls the same mobile
preview action as the shop and checks that the exception remains personal.

The v0.2.48 candidate already passed the preview assertion. It then expected
47 signature boosters, the old roster. The test now names the 70 supported
duelist IDs and independently checks the three special loadouts. It exercises
210 act-specific shops, validates the preview identity and positive odds for
every sampled pull, and retains the era and saved-shop assertions.
