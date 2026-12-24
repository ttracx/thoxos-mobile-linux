# ThoxOS Mobile branding

The app and launcher use the public [THOX website icon](https://www.thox.ai/favicon.svg), stored in [app/thoxos.svg](app/thoxos.svg). Its geometry matches the [Lucide CPU icon](https://github.com/lucide-icons/lucide/blob/0.468.0/icons/cpu.svg). The package includes [Lucide’s license and credits](LICENSE.lucide).

The background is a two-color gradient created for this package. It can be rebuilt with ImageMagick from the package directory.

```bash
magick -size 96x208 -define gradient:center=88,115 -define gradient:radii=84,110 \
  radial-gradient:'#0A3022-#09090B' -depth 8 -strip PNG24:theme/backgrounds/portal.png
```

The THOX, ThoxOS and ThoxMind names identify THOX.ai products. The code license grants no trademark rights. Omamobile and its contributors retain their credits. Each bundled component retains its own terms.
