# Third-party software

- [Three.js r160](https://github.com/mrdoob/three.js/tree/r160) renders the scene. The browser bundle is stored in [engine/web/three.min.js](engine/web/three.min.js) with its [MIT notice](engine/web/THREE-LICENSE.txt).
- [MuJoCo](https://github.com/google-deepmind/mujoco) and [NumPy](https://github.com/numpy/numpy) are installed separately using [requirements.txt](engine/requirements.txt).
- [Blender](https://www.blender.org/) is an optional tool for generating the visual geometry. Its executable and system fonts are not distributed here.
- The optional [capture script](engine/capture.py) uses Playwright, Chromium or Chrome, and FFmpeg. These tools are installed separately.

Project-specific geometry comes from the [Blender generators](blender/README.md). The [screenshots](docs/gallery.md) show the local simulation. We used ImageGen to illustrate the [banner](docs/images/forma-banner.png) based on a [frame from generation 38](docs/images/forma.png).
