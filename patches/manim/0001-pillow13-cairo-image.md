# Backport Manim's Cairo image fix for Pillow 13

Manim 0.19.0 (MIT), installed in the already approved local 25-module profile,
uses Image.fromarray over a floating-point zero array with RGBA mode. Pillow
13 removed that conversion. A real material-backed ImageMobject scene failed
in both the worker and the unchanged original runtime; text/TeX-only scenes
had not exercised this path.

Backport the exact implementation in [ManimCommunity/manim#5074](https://github.com/ManimCommunity/manim/pull/5074),
merged as 3e19ee016fe602cbd7dee43e9b44907c7220b5b4: create an explicitly transparent
RGBA image with Image.new. [Pillow's removal note](https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html)
confirms the removed operation. No package is upgraded/downgraded or added.
The original [Manim MIT notice](../../docs/licenses/native-final-engines/files/78e87bb648bdf08c827dd398a11e29cbdf74c3203969d3738dba3eb09d5c2022.txt)
stays unchanged in both images.

The first-party build helper deploy/patch_manim_pillow13.py refuses any package
version except 0.19.0, any source hash except
8b50facd8d08b8b9d6074d5ee1ba3ed1c675e95ed0d4fedea076fc7c676a4848, or a non-unique match.
The resulting camera source is
a1f5ce6605558988357a94312665b5090a8f3ba29e9be68ce67b0e77486a9e80.
This is an explicitly modified dependency file; its wheel RECORD remains the
original publisher's receipt and must not be presented as an unmodified file.
All other dependency versions, native source and notices stay unchanged.

Dockerfile.manim-compatible makes a corrective standalone API/CLI layer;
Dockerfile.manim-worker applies the same fix in the contained executor. Both
are local personal/development only, default off and not distributed, retaining
the parent profile's existing restrictions. This is outside the pinned native
subtrees; their patch budgets do not change. No owner deployment is performed.

Validation: full original backend suite 13,759 pass / 127 original skips / zero
failures, 31 passing subtests; actual image-backed render, all native qualities,
anchored images and geometry pass in the isolated worker; original packaged CLI
start/stop twice passes on the standalone compatible image. See the containment
review for exact images, raw receipts and remaining integration acceptance.
Rollback: select the immutable parent API, remove this optional corrective layer
and worker overlay; do not remove or migrate any learner data.
