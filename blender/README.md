# Building the FORMA geometry

The viewer loads the committed [module geometry](../engine/web/parts.js) and [track geometry](../engine/web/stage.js). Rebuild them only when editing the models. The scripts create local editable Blender files and write generated JavaScript into the viewer. Run the commands in a clean checkout to avoid replacing your edits.

Tested with Blender 5.3.1 on Windows. Use a shell with `blender` on PATH. The generators use Blender's built-in Python API. Calibri Bold is optional for the catalog labels. The geometry export excludes the catalog typography.

From the repository root, run the commands in order.

```shell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P blender/make_modules.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P blender/make_extension.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P blender/maps/build_maps.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P engine/export_parts.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 blender/maps/maps.blend -P blender/stage-export.py
python blender/stage-pack.py
```

| Output | Contents |
|---|---|
| `blender/modules.blend` | Core, beams, joints and starter modules |
| `blender/extension.blend` | Additional structures, sensors and power modules |
| `blender/maps/maps.blend` | Flat, uphill and ridged tracks with three surface variants |
| `engine/work/export_report.json` | Segment counts, source hashes and export checks |

The physical model lives in [rig.py](../engine/rig.py) and [hulls.py](../engine/hulls.py). Editing a visual mesh alone leaves its collision geometry unchanged. Review [ports](../engine/ports.json) and [bounds](../engine/bounds.json) for any dimensional change. Run `python engine/tests/hull_test.py` to check the physical model.
