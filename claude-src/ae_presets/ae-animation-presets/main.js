// AE Animation Presets - independent recreation panel (AureaScript, no regular expressions)
// Catalog entry: [name, folder, kind, unit, dx, dy, rot, scale, opacity, dur, stagger, random, ease, fxMatchName, color, style]
var AP_CATALOG = [
["Apparition", "Backgrounds", "background", "layer", 7, 69, 3, 100, 100, 1.92, 0.07, 0, 2, "", "#FFD23B", "generate"],
["Blocks", "Backgrounds", "background", "layer", 0, 60, 0, 100, 100, 1.68, 0.11, 0, 2, "ADBE Grid", "#8A5A2B", "generate"],
["Cinders", "Backgrounds", "background", "layer", 0, 51, 0, 100, 100, 1.68, 0.05, 0, 3, "ADBE Particle Playground", "#7CFF5B", "generate"],
["Circuit", "Backgrounds", "background", "layer", 0, 51, 0, 100, 100, 1.2, 0.09, 0, 1, "ADBE Grid", "#101820", "generate"],
["Cosmic Power", "Backgrounds", "background", "layer", 0, 60, 0, 100, 100, 0.6, 0.11, 0, 2, "", "#8A5A2B", "generate"],
["Creepy Curtain", "Backgrounds", "background", "layer", -14, 51, -6, 100, 100, 2.04, 0.09, 0, 1, "", "#101820", "generate"],
["Deep Tissue", "Backgrounds", "background", "layer", 7, 69, 3, 100, 100, 1.32, 0.11, 0, 1, "", "#FF8A3B", "generate"],
["Fog Lights", "Backgrounds", "background", "layer", 7, 60, 3, 100, 100, 1.68, 0.03, 0, 3, "ADBE Fractal Noise", "#4D7CFF", "generate"],
["Germs", "Backgrounds", "background", "layer", 7, 51, 3, 100, 100, 1.8, 0.11, 0, 0, "ADBE Cell Pattern", "#3BD1FF", "generate"],
["Green Crystals", "Backgrounds", "background", "layer", 7, 51, 3, 100, 100, 1.2, 0.07, 0, 0, "ADBE Crystallize", "#3BD1FF", "generate"],
["Indigestion", "Backgrounds", "background", "layer", 0, 51, 0, 100, 100, 0.96, 0.13, 0, 2, "", "#2EE6A8", "generate"],
["Infection", "Backgrounds", "background", "layer", 0, 60, 0, 100, 100, 0.6, 0.03, 0, 0, "ADBE Cell Pattern", "#B36BFF", "generate"],
["Lightning Bend", "Backgrounds", "background", "layer", -7, 60, -3, 100, 100, 1.08, 0.05, 0, 0, "ADBE Lightning", "#B36BFF", "generate"],
["Magma", "Backgrounds", "background", "layer", -14, 69, -6, 100, 100, 0.72, 0.09, 0, 1, "ADBE Fractal Noise", "#FF8A3B", "generate"],
["Orb", "Backgrounds", "background", "layer", -7, 69, -3, 100, 100, 0.84, 0.13, 0, 2, "ADBE Circle", "#FFD23B", "generate"],
["Pixels", "Backgrounds", "background", "layer", 7, 51, 3, 100, 100, 1.68, 0.07, 0, 2, "ADBE Mosaic", "#2EE6A8", "generate"],
["Racing Rectangles", "Backgrounds", "background", "layer", 14, 69, 6, 100, 100, 0.84, 0.09, 0, 0, "", "#F5F0E6", "generate"],
["Red Speed", "Backgrounds", "background", "layer", 14, 51, 6, 100, 100, 0.6, 0.13, 0, 3, "", "#7CFF5B", "generate"],
["River", "Backgrounds", "background", "layer", 7, 51, 3, 100, 100, 1.44, 0.13, 0, 2, "ADBE Wave Warp", "#2EE6A8", "generate"],
["Rose Light", "Backgrounds", "background", "layer", -7, 51, -3, 100, 100, 1.08, 0.05, 0, 2, "", "#2EE6A8", "generate"],
["Silk", "Backgrounds", "background", "layer", -14, 51, -6, 100, 100, 1.32, 0.07, 0, 1, "ADBE Turbulent Displace", "#101820", "generate"],
["Smoke Rising", "Backgrounds", "background", "layer", -7, 69, -3, 100, 100, 1.92, 0.11, 0, 1, "ADBE Fractal Noise", "#FF8A3B", "generate"],
["Sweeping Curves", "Backgrounds", "background", "layer", 314, -171, 51, 100, 100, 1.44, 0.15, 0, 1, "", "#FF8A3B", "generate"],
["Anime Radial", "Backgrounds", "background", "layer", 14, 51, 6, 100, 100, 2.04, 0.13, 0, 1, "", "#101820", "generate"],
["Anime Speed Lines", "Backgrounds", "background", "line", 7, 69, 3, 100, 100, 2.04, 0.13, 0, 0, "", "#F5F0E6", "generate"],
["Autoscroll - horizontal", "Behaviors", "behavior", "layer", 600, 0, 270, 100, 100, 1.44, 0.13, 0, 1, "", "#FF3B6B", "behavior"],
["Autoscroll - vertical", "Behaviors", "behavior", "layer", 0, 609, 360, 100, 100, 0.96, 0.15, 0, 3, "", "#C0C8D8", "behavior"],
["Drift Over Time", "Behaviors", "behavior", "layer", 127, 60, 3, 100, 100, 0.72, 0.03, 0, 2, "", "#8A5A2B", "behavior"],
["Fade In Over Layer Below", "Behaviors", "behavior", "layer", 7, 60, 3, 100, 0, 0.72, 0.15, 0, 1, "", "#FF3B6B", "behavior"],
["Fade In+Out - frames", "Behaviors", "behavior", "layer", -14, 69, -6, 100, 0, 0.96, 0.13, 0, 3, "", "#C0C8D8", "behavior"],
["Fade In+Out - msec", "Behaviors", "behavior", "layer", 7, 51, 3, 100, 0, 1.44, 0.05, 0, 1, "", "#101820", "behavior"],
["Fade Out Over Layer Below", "Behaviors", "behavior", "layer", -7, 69, -3, 100, 0, 1.08, 0.05, 0, 3, "", "#C0C8D8", "behavior"],
["Opacity Flash - layer markers", "Behaviors", "behavior", "layer", 7, 69, 3, 100, 0, 0.35, 0.03, 0, 2, "ADBE Exposure", "#FFD23B", "flicker"],
["Opacity Flash - random", "Behaviors", "behavior", "layer", 147, 81, 47, 100, 0, 0.35, 0.11, 1, 3, "ADBE Exposure", "#7CFF5B", "flicker"],
["Rotate Over Time", "Behaviors", "behavior", "layer", 14, 51, 366, 100, 100, 2.04, 0.07, 0, 3, "", "#7CFF5B", "behavior"],
["Scale Bounce - layer markers", "Behaviors", "behavior", "layer", 14, -311, 6, 80, 0, 0.96, 0.11, 0, 2, "", "#FFD23B", "bounce"],
["Scale Bounce - random", "Behaviors", "behavior", "layer", -294, -81, -50, 20, 0, 1.56, 0.07, 1, 3, "", "#C0C8D8", "bounce"],
["Wiggle - gelatin", "Behaviors", "behavior", "layer", 14, 51, 6, 45, 0, 1.68, 0.11, 0, 1, "", "#101820", "wiggle"],
["Wiggle - position", "Behaviors", "behavior", "layer", 0, 69, 0, 100, 0, 1.44, 0.11, 0, 0, "", "#F5F0E6", "wiggle"],
["Wiggle - rotation", "Behaviors", "behavior", "layer", 7, 60, 3, 100, 0, 0.96, 0.09, 0, 3, "", "#4D7CFF", "wiggle"],
["Wiggle - scale", "Behaviors", "behavior", "layer", 0, 60, 0, 50, 0, 0.84, 0.13, 0, 0, "", "#B36BFF", "wiggle"],
["Wiggle - shear", "Behaviors", "behavior", "layer", -14, 51, -6, 100, 0, 0.6, 0.07, 0, 3, "", "#7CFF5B", "wiggle"],
["Wigglerama", "Behaviors", "behavior", "layer", 0, 60, 0, 100, 0, 1.08, 0.11, 0, 3, "", "#4D7CFF", "wiggle"],
["Random Colors", "Behaviors", "behavior", "layer", 0, -180, -66, 100, 100, 0.6, 0.05, 1, 3, "", "#4D7CFF", "behavior"],
["Random On-Off", "Behaviors", "behavior", "layer", -294, -81, 16, 100, 100, 1.56, 0.07, 1, 0, "", "#F5F0E6", "behavior"],
["Random Whole Numbers", "Behaviors", "behavior", "layer", -294, 99, -50, 100, 0, 0.96, 0.11, 1, 2, "", "#FFD23B", "randnum"],
["Wave Value Generator", "Behaviors", "behavior", "layer", 14, 60, 6, 100, 0, 0.84, 0.11, 0, 0, "", "#B36BFF", "wiggle"],
["Bloom - brights", "Image - Creative", "image", "layer", 406, -9, -6, 100, 100, 0.72, 0.03, 0, 2, "ADBE Glow", "#2EE6A8", "image"],
["Bloom - brights+darks", "Image - Creative", "image", "layer", 434, -9, 6, 100, 100, 0.72, 0.05, 0, 0, "ADBE Glow", "#3BD1FF", "image"],
["Bloom - crystallize 1", "Image - Creative", "image", "layer", -14, -9, -6, 100, 100, 2.04, 0.07, 0, 2, "ADBE Glow", "#2EE6A8", "image"],
["Bloom - crystallize 2", "Image - Creative", "image", "layer", 0, -9, 0, 100, 100, 0.6, 0.03, 0, 1, "ADBE Glow", "#101820", "image"],
["Colorize - blue wash", "Image - Creative", "image", "layer", -14, 0, -6, 100, 100, 1.56, 0.15, 0, 0, "ADBE Tint", "#B36BFF", "image"],
["Colorize - gold dip", "Image - Creative", "image", "layer", 14, 9, 6, 100, 100, 0.6, 0.11, 0, 1, "ADBE Tint", "#FF8A3B", "image"],
["Colorize - infrared", "Image - Creative", "image", "layer", 7, 9, 3, 100, 100, 2.04, 0.15, 0, 2, "ADBE Tint", "#FFD23B", "image"],
["Colorize - moonshadows", "Image - Creative", "image", "layer", -14, 9, -6, 100, 100, 0.6, 0.05, 0, 1, "ADBE Tint", "#FF8A3B", "image"],
["Colorize - red hand tint", "Image - Creative", "image", "layer", 0, 9, 0, 100, 100, 1.08, 0.07, 0, 1, "ADBE Tint", "#FF8A3B", "image"],
["Colorize - royal purple", "Image - Creative", "image", "layer", -7, -9, -3, 100, 100, 1.44, 0.03, 0, 2, "ADBE Tint", "#2EE6A8", "image"],
["Colorize - sepia", "Image - Creative", "image", "layer", 7, 9, 3, 100, 100, 0.96, 0.13, 0, 2, "ADBE Tint", "#FFD23B", "image"],
["Colorize - sky blue", "Image - Creative", "image", "layer", -7, -9, -3, 100, 100, 0.6, 0.15, 0, 2, "ADBE Tint", "#2EE6A8", "image"],
["Colorize - sky orange", "Image - Creative", "image", "layer", -14, 0, -6, 100, 100, 1.32, 0.05, 0, 2, "ADBE Tint", "#8A5A2B", "image"],
["Colorize - sunset gradient", "Image - Creative", "image", "layer", 14, -9, 6, 100, 100, 0.6, 0.15, 0, 1, "ADBE Tint", "#101820", "image"],
["Contrast - luminance", "Image - Creative", "image", "layer", -7, 9, -3, 100, 100, 1.32, 0.11, 0, 1, "ADBE Brightness & Contrast", "#FF8A3B", "image"],
["Contrast - saturation", "Image - Creative", "image", "layer", -14, -9, -6, 100, 100, 1.2, 0.03, 0, 2, "ADBE Brightness & Contrast", "#2EE6A8", "image"],
["Dimension - bevel+shadow", "Image - Creative", "image", "layer", 0, 0, 0, 100, 100, 0.6, 0.11, 0, 2, "ADBE Bevel Alpha", "#8A5A2B", "image"],
["Dimension - glow+shadow", "Image - Creative", "image", "layer", 0, 0, 0, 100, 100, 1.92, 0.07, 0, 0, "ADBE Glow", "#B36BFF", "image"],
["Grayscale", "Image - Creative", "image", "layer", 14, -9, 6, 100, 100, 1.2, 0.03, 0, 1, "ADBE Black&White", "#101820", "image"],
["Inset Video - framed", "Image - Creative", "image", "layer", 0, 9, 0, 100, 100, 0.96, 0.09, 0, 3, "ADBE Drop Shadow", "#C0C8D8", "image"],
["Inset Video - torn edges", "Image - Creative", "image", "layer", -14, -9, -6, 100, 100, 1.08, 0.09, 0, 3, "ADBE Drop Shadow", "#7CFF5B", "image"],
["Left Third - scoop mask NTSC", "Image - Creative", "image", "layer", -420, 9, 0, 100, 100, 1.56, 0.07, 0, 3, "", "#C0C8D8", "image"],
["Left Third - scoop mask PAL", "Image - Creative", "image", "layer", -434, 0, -6, 100, 100, 1.2, 0.13, 0, 1, "", "#FF3B6B", "image"],
["Lower Third - scoop mask NTSC", "Image - Creative", "image", "layer", -14, 0, -6, 100, 100, 1.68, 0.03, 0, 2, "", "#8A5A2B", "image"],
["Lower Third - scoop mask PAL", "Image - Creative", "image", "layer", -7, 9, -3, 100, 100, 0.96, 0.05, 0, 2, "", "#FFD23B", "image"],
["Lower Third Holdout - darken", "Image - Creative", "image", "layer", -7, 9, -3, 100, 100, 1.2, 0.15, 0, 3, "", "#C0C8D8", "image"],
["Lower Third Holdout - saturate", "Image - Creative", "image", "layer", -7, -9, -3, 100, 100, 2.04, 0.11, 0, 0, "", "#3BD1FF", "image"],
["Mood Lighting - amorphous", "Image - Creative", "image", "layer", 14, -9, 6, 100, 100, 0.96, 0.13, 0, 3, "ADBE Curves", "#7CFF5B", "image"],
["Mood Lighting - digital", "Image - Creative", "image", "layer", -14, 0, -6, 100, 100, 1.2, 0.03, 0, 0, "ADBE Curves", "#B36BFF", "image"],
["Mood Lighting - streaks", "Image - Creative", "image", "layer", 14, 0, 6, 100, 100, 1.08, 0.13, 0, 3, "ADBE Curves", "#4D7CFF", "image"],
["Vignette Lighting", "Image - Creative", "image", "layer", 0, -9, 0, 100, 100, 1.08, 0.09, 0, 3, "ADBE Vignette", "#7CFF5B", "image"],
["Bad TV 1 - warp", "Image - Special Effects", "image", "layer", 14, 0, 6, 100, 100, 1.2, 0.09, 0, 1, "ADBE Turbulent Displace", "#FF3B6B", "image"],
["Bad TV 2 - old", "Image - Special Effects", "image", "layer", 0, 9, 0, 100, 100, 1.2, 0.09, 0, 0, "ADBE Turbulent Displace", "#F5F0E6", "image"],
["Bad TV 3 - weak", "Image - Special Effects", "image", "layer", -14, 0, -6, 100, 100, 1.92, 0.09, 0, 2, "ADBE Turbulent Displace", "#8A5A2B", "image"],
["Cracked Tiles", "Image - Special Effects", "image", "layer", 0, -9, 0, 100, 100, 1.08, 0.03, 0, 2, "ADBE Cell Pattern", "#2EE6A8", "image"],
["Embossed Multiple Exposure", "Image - Special Effects", "image", "line", 7, -9, 3, 100, 100, 0.84, 0.11, 0, 3, "ADBE Emboss", "#7CFF5B", "image"],
["Light Leaks - layer markers", "Image - Special Effects", "image", "layer", -7, 9, -3, 100, 100, 0.72, 0.13, 0, 1, "ADBE Lens Flare", "#FF8A3B", "image"],
["Light Leaks - random", "Image - Special Effects", "image", "layer", -294, 9, 82, 100, 100, 0.96, 0.05, 1, 3, "ADBE Lens Flare", "#C0C8D8", "image"],
["Motion Registration Errors", "Image - Special Effects", "image", "layer", 0, 9, 0, 100, 100, 1.8, 0.13, 0, 2, "", "#FFD23B", "image"],
["Night Vision", "Image - Special Effects", "image", "layer", 14, 0, 6, 100, 100, 1.08, 0.09, 0, 2, "ADBE Night Vision", "#8A5A2B", "image"],
["Alpha From Lightness (Unmult)", "Image - Utilities", "image", "layer", -14, -9, -6, 100, 100, 1.32, 0.03, 0, 1, "ADBE Extract", "#101820", "image"],
["Compress-Expand Dynamic Range", "Image - Utilities", "image", "layer", 0, 9, 0, 100, 100, 1.08, 0.11, 0, 2, "", "#FFD23B", "image"],
["Crop Edges", "Image - Utilities", "image", "layer", 7, -9, 3, 100, 100, 1.44, 0.11, 0, 3, "ADBE Crop", "#7CFF5B", "image"],
["Flip", "Image - Utilities", "image", "layer", 14, 9, 366, 100, 100, 0.96, 0.15, 0, 0, "ADBE Transform", "#F5F0E6", "image"],
["Flip + Flop", "Image - Utilities", "image", "layer", 7, 0, 273, 100, 100, 0.72, 0.05, 0, 0, "ADBE Transform", "#B36BFF", "image"],
["Flop", "Image - Utilities", "image", "layer", -7, -9, -3, 100, 100, 1.8, 0.07, 0, 3, "ADBE Transform", "#7CFF5B", "image"],
["Invert Alpha", "Image - Utilities", "image", "layer", -7, 0, -3, 100, 100, 1.2, 0.13, 0, 1, "ADBE Invert", "#FF3B6B", "image"],
["Keylight + Key Cleaner + Advanced Spill Suppressor", "Image - Utilities", "image", "layer", 14, 9, 6, 100, 100, 1.44, 0.09, 0, 3, "ADBE Keylight", "#C0C8D8", "image"],
["Mandathorns", "Shapes", "shape", "layer", -14, 60, -6, 100, 100, 0.84, 0.05, 0, 3, "", "#4D7CFF", "generate"],
["Neon Flower", "Shapes", "shape", "layer", 7, 60, 3, 100, 100, 1.32, 0.05, 0, 0, "ADBE Glow", "#B36BFF", "generate"],
["Protection", "Shapes", "shape", "layer", 7, 60, 3, 100, 100, 1.56, 0.15, 0, 1, "", "#FF3B6B", "generate"],
["Pulsing Snake", "Shapes", "shape", "layer", 0, 60, 0, 100, 100, 1.08, 0.03, 0, 1, "", "#FF3B6B", "generate"],
["Radar Stopwatch", "Shapes", "shape", "layer", 14, 60, 6, 100, 100, 0.96, 0.15, 0, 3, "", "#4D7CFF", "generate"],
["Spiral Magic", "Shapes", "shape", "layer", 307, -180, 48, 100, 100, 0.96, 0.03, 0, 2, "", "#8A5A2B", "generate"],
["Swoop", "Shapes", "shape", "layer", 14, 51, 6, 100, 100, 0.6, 0.09, 0, 0, "", "#3BD1FF", "generate"],
["Tunnel Drain", "Shapes", "shape", "layer", 0, -529, 0, 100, 100, 0.96, 0.15, 0, 1, "", "#101820", "generate"],
["Woven Celtic", "Shapes", "shape", "layer", 14, 69, 6, 100, 100, 1.32, 0.11, 0, 3, "", "#C0C8D8", "generate"],
["Woven Springs", "Shapes", "shape", "layer", 7, 51, 3, 100, 100, 1.32, 0.11, 0, 3, "", "#7CFF5B", "generate"],
["LT_blue double slant+anim", "Shapes", "shape", "layer", 7, 51, 3, 100, 100, 1.32, 0.13, 0, 2, "", "#2EE6A8", "generate"],
["LT_blue double-still", "Shapes", "shape", "layer", 0, 51, 0, 100, 100, 1.2, 0.13, 0, 1, "", "#101820", "generate"],
["LT_dashed underscore-still", "Shapes", "shape", "layer", 0, 49, 0, 100, 100, 1.92, 0.03, 0, 3, "", "#C0C8D8", "generate"],
["LT_double bubble-still", "Shapes", "shape", "layer", 7, 60, 3, 100, 100, 0.6, 0.03, 0, 0, "", "#B36BFF", "generate"],
["LT_fade bar-still", "Shapes", "shape", "layer", 14, 60, 6, 100, 100, 2.04, 0.15, 0, 0, "", "#B36BFF", "generate"],
["LT_neutral gradient+anim", "Shapes", "shape", "layer", 14, 60, 6, 100, 100, 0.6, 0.11, 0, 2, "", "#8A5A2B", "generate"],
["LT_neutral gradient-still", "Shapes", "shape", "layer", -7, 51, -3, 100, 100, 0.96, 0.03, 0, 0, "", "#3BD1FF", "generate"],
["LT_red skew glow+anim", "Shapes", "shape", "layer", 7, 51, 3, 100, 100, 1.8, 0.15, 0, 1, "ADBE Glow", "#101820", "generate"],
["LT_slant underscore-still", "Shapes", "shape", "layer", -14, 49, -6, 100, 100, 2.04, 0.07, 0, 0, "", "#F5F0E6", "generate"],
["LT_underhook-still", "Shapes", "shape", "layer", 7, 69, 3, 100, 100, 0.6, 0.15, 0, 3, "", "#C0C8D8", "generate"],
["Pulsing Circles", "Shapes", "shape", "layer", 300, -189, 45, 100, 100, 1.8, 0.09, 0, 3, "", "#7CFF5B", "generate"],
["Spiralgear", "Shapes", "shape", "layer", 314, -180, 51, 100, 100, 0.6, 0.13, 0, 0, "", "#B36BFF", "generate"],
["Sunflower - animated", "Shapes", "shape", "layer", 14, 69, 6, 100, 100, 1.92, 0.15, 0, 0, "", "#F5F0E6", "generate"],
["Alien Calligraphy", "Shapes", "shape", "layer", -14, 60, -6, 100, 100, 1.44, 0.13, 0, 1, "", "#FF3B6B", "generate"],
["Schematic - antennas", "Shapes", "shape", "layer", 14, 51, 6, 100, 100, 1.2, 0.05, 0, 1, "", "#101820", "generate"],
["Schematic - batteries", "Shapes", "shape", "layer", 7, 51, 3, 100, 100, 1.8, 0.07, 0, 1, "", "#101820", "generate"],
["Schematic - capacitors", "Shapes", "shape", "layer", 0, 51, 0, 100, 100, 0.72, 0.15, 0, 2, "", "#2EE6A8", "generate"],
["Schematic - diodes", "Shapes", "shape", "layer", 14, 51, 6, 100, 100, 1.44, 0.05, 0, 0, "", "#3BD1FF", "generate"],
["Schematic - grounds", "Shapes", "shape", "layer", 7, 51, 3, 100, 100, 0.72, 0.15, 0, 1, "", "#101820", "generate"],
["Schematic - inductors", "Shapes", "shape", "layer", 14, 60, 6, 100, 100, 1.08, 0.03, 0, 3, "", "#4D7CFF", "generate"],
["Schematic - logic symbols", "Shapes", "shape", "layer", -14, 51, -6, 100, 100, 1.44, 0.11, 0, 0, "", "#3BD1FF", "generate"],
["Schematic - resistors", "Shapes", "shape", "layer", 14, 69, 6, 100, 100, 1.68, 0.15, 0, 0, "", "#F5F0E6", "generate"],
["Schematic - transformers", "Shapes", "shape", "layer", -7, 51, -3, 100, 100, 0.84, 0.13, 0, 2, "", "#2EE6A8", "generate"],
["Schematic - transistors", "Shapes", "shape", "layer", 14, 69, 6, 100, 100, 1.2, 0.09, 0, 2, "", "#FFD23B", "generate"],
["Schematic - tubes", "Shapes", "shape", "layer", -7, 51, -3, 100, 100, 1.92, 0.15, 0, 0, "", "#3BD1FF", "generate"],
["Blaster", "Sound Effects", "sound", "layer", 7, 60, 3, 100, 100, 2.04, 0.11, 0, 1, "", "#FF3B6B", "sound"],
["Busy", "Sound Effects", "sound", "layer", -14, 69, -6, 100, 100, 1.68, 0.07, 0, 0, "", "#F5F0E6", "sound"],
["CallAdobe", "Sound Effects", "sound", "layer", -7, 51, -3, 100, 100, 1.92, 0.15, 0, 0, "", "#3BD1FF", "sound"],
["DialTone-US", "Sound Effects", "sound", "layer", 7, 60, 3, 100, 100, 0.84, 0.15, 0, 1, "", "#FF3B6B", "sound"],
["DTMF", "Sound Effects", "sound", "layer", 14, 69, 6, 100, 100, 0.6, 0.13, 0, 0, "", "#F5F0E6", "sound"],
["PhoneCompany", "Sound Effects", "sound", "layer", -14, 60, -6, 100, 100, 1.44, 0.03, 0, 3, "", "#4D7CFF", "sound"],
["RingingPhone-US", "Sound Effects", "sound", "layer", 0, 60, 0, 100, 100, 1.08, 0.09, 0, 2, "", "#8A5A2B", "sound"],
["Blue Bars", "Synthetics", "synthetic", "layer", -7, 51, -3, 100, 100, 0.72, 0.11, 0, 3, "", "#7CFF5B", "generate"],
["Cells", "Synthetics", "synthetic", "layer", -14, 69, -6, 100, 100, 1.32, 0.09, 0, 2, "ADBE Cell Pattern", "#FFD23B", "generate"],
["Digital", "Synthetics", "synthetic", "layer", 7, 60, 3, 100, 100, 1.56, 0.03, 0, 1, "ADBE Fractal Noise", "#FF3B6B", "generate"],
["Ethereal", "Synthetics", "synthetic", "layer", 0, 60, 0, 100, 100, 1.68, 0.07, 0, 3, "", "#4D7CFF", "generate"],
["Gold Ambiance", "Synthetics", "synthetic", "layer", -7, 60, -3, 100, 100, 1.92, 0.11, 0, 2, "", "#8A5A2B", "generate"],
["Lightning - Horizontal", "Synthetics", "synthetic", "layer", 0, 51, 0, 100, 100, 1.08, 0.05, 0, 3, "ADBE Lightning", "#7CFF5B", "generate"],
["Lightning - Vertical", "Synthetics", "synthetic", "layer", -7, 51, -3, 100, 100, 0.96, 0.09, 0, 3, "ADBE Lightning", "#7CFF5B", "generate"],
["Mosaic", "Synthetics", "synthetic", "layer", -14, 69, -6, 100, 100, 1.08, 0.11, 0, 1, "ADBE Mosaic", "#FF8A3B", "generate"],
["Orange Streaks", "Synthetics", "synthetic", "layer", -7, 51, -3, 100, 100, 0.96, 0.09, 0, 3, "", "#7CFF5B", "generate"],
["Smoke - Drifting", "Synthetics", "synthetic", "layer", -14, 60, -6, 100, 100, 0.84, 0.09, 0, 3, "ADBE Fractal Noise", "#4D7CFF", "generate"],
["Starburst Spin", "Synthetics", "synthetic", "layer", 14, 51, 186, 100, 100, 1.56, 0.05, 0, 1, "", "#101820", "generate"],
["CD Back", "Synthetics", "synthetic", "layer", -14, 51, -6, 100, 100, 1.92, 0.09, 0, 0, "", "#3BD1FF", "generate"],
["Chip Foil", "Synthetics", "synthetic", "layer", 14, 69, 6, 100, 100, 1.08, 0.09, 0, 0, "", "#F5F0E6", "generate"],
["Holographic Foil", "Synthetics", "synthetic", "layer", 14, 60, 6, 100, 100, 1.08, 0.07, 0, 2, "", "#8A5A2B", "generate"],
["Topographic Lines", "Synthetics", "synthetic", "line", -7, 69, -3, 100, 100, 0.96, 0.09, 0, 3, "", "#C0C8D8", "generate"],
["3D Basic Position Z Cascade", "Text - 3D Text", "text-in", "char", 14, 69, 96, 70, 0, 2.04, 0.11, 0, 1, "", "#FF8A3B", "spin"],
["3D Basic Position Z Typeon", "Text - 3D Text", "text-in", "char", -14, 69, 84, 70, 0, 1.56, 0.15, 0, 2, "", "#FFD23B", "spin"],
["3D Basic Rotate X Cascade", "Text - 3D Text", "text-in", "char", -14, 69, 354, 70, 0, 2.04, 0.05, 0, 1, "", "#FF8A3B", "spin"],
["3D Basic Rotate Y Cascade", "Text - 3D Text", "text-in", "char", -7, 60, 267, 70, 0, 1.56, 0.07, 0, 0, "", "#B36BFF", "spin"],
["3D Bouncing In Centered", "Text - 3D Text", "text-in", "char", -7, -329, 87, 70, 0, 1.68, 0.09, 0, 3, "", "#7CFF5B", "bounce"],
["3D Fall Back Scale & Skew", "Text - 3D Text", "text-in", "char", -7, -520, 87, 35, 0, 0.72, 0.03, 0, 3, "", "#4D7CFF", "pop"],
["3D Fall Back Scramble & Blur", "Text - 3D Text", "text-in", "char", 294, -81, 28, 130, 0, 1.32, 0.07, 1, 2, "ADBE Gaussian Blur 2", "#FFD23B", "scramble"],
["3D Flip In Rotate X", "Text - 3D Text", "text-in", "char", -14, 69, 354, 70, 0, 1.68, 0.13, 0, 1, "ADBE Transform", "#FF8A3B", "spin"],
["3D Flip Out Rotate X", "Text - 3D Text", "text-in", "char", -14, 69, 354, 70, 0, 0.84, 0.07, 0, 0, "ADBE Transform", "#F5F0E6", "spin"],
["3D Flip Up Reflection", "Text - 3D Text", "text-in", "char", 14, 140, 276, 70, 0, 1.68, 0.07, 0, 2, "ADBE Transform", "#8A5A2B", "spin"],
["3D Flutter In From Left", "Text - 3D Text", "text-in", "char", -420, 51, 90, 70, 0, 0.84, 0.03, 0, 0, "", "#3BD1FF", "spin"],
["3D Flutter In Random Order", "Text - 3D Text", "text-in", "char", -294, -279, -28, 70, 0, 1.32, 0.03, 1, 1, "", "#101820", "spin"],
["3D Flutter Out From Right", "Text - 3D Text", "text-in", "char", 406, 60, 84, 70, 0, 2.04, 0.15, 0, 2, "", "#8A5A2B", "out"],
["3D Fly Down & Unfold", "Text - 3D Text", "text-in", "char", -373, -9, 93, 70, 0, 1.08, 0.13, 0, 3, "", "#7CFF5B", "slide"],
["3D Fly Down Behind Camera", "Text - 3D Text", "text-in", "char", -394, 0, 84, 70, 0, 0.6, 0.13, 0, 3, "", "#4D7CFF", "slide"],
["3D Fly Down Random & Rotate Y", "Text - 3D Text", "text-in", "char", 147, 0, 69, 70, 0, 1.92, 0.09, 1, 2, "", "#8A5A2B", "slide"],
["3D Lines Zoom In", "Text - 3D Text", "text-in", "line", 0, 60, 90, 50, 0, 0.72, 0.15, 0, 3, "", "#4D7CFF", "pop"],
["3D Rain Down Words & Colors", "Text - 3D Text", "text-in", "word", 0, -529, 90, 70, 0, 0.72, 0.11, 0, 2, "", "#2EE6A8", "spin"],
["3D Random Spike Tumble", "Text - 3D Text", "text-in", "char", 147, 180, -63, 70, 0, 0.6, 0.13, 1, 1, "", "#FF3B6B", "spin"],
["3D Resolve Position", "Text - 3D Text", "text-in", "char", 7, 60, 93, 70, 0, 1.68, 0.13, 0, 1, "", "#FF3B6B", "spin"],
["3D Rotate around Circle", "Text - 3D Text", "text-in", "char", 293, -189, 177, 70, 0, 0.96, 0.07, 0, 2, "", "#2EE6A8", "path"],
["3D Rotate in by Character", "Text - 3D Text", "text-in", "char", -14, 69, 354, 70, 0, 0.96, 0.07, 0, 3, "", "#C0C8D8", "spin"],
["3D Rotate out by Word", "Text - 3D Text", "text-in", "word", -7, 60, 267, 70, 0, 1.68, 0.11, 0, 0, "", "#B36BFF", "spin"],
["3D Scramble in Position Z", "Text - 3D Text", "text-in", "char", -147, 279, -47, 70, 0, 1.8, 0.15, 1, 0, "", "#F5F0E6", "scramble"],
["3D Spiral Down & Unfold", "Text - 3D Text", "text-in", "char", 307, -171, 48, 70, 0, 1.68, 0.05, 0, 2, "", "#FFD23B", "path"],
["3D Spiral Rotate In by Line", "Text - 3D Text", "text-in", "line", 314, -180, 276, 70, 0, 1.68, 0.05, 0, 3, "", "#4D7CFF", "path"],
["3D Spiral Rotate Out by Line", "Text - 3D Text", "text-in", "line", 300, -180, 270, 70, 0, 1.68, 0.11, 0, 1, "", "#FF3B6B", "path"],
["3D Swing Around on Path", "Text - 3D Text", "text-in", "char", 314, -180, 51, 70, 0, 2.04, 0.03, 0, 1, "", "#FF3B6B", "path"],
["3D Tumble Words Forward", "Text - 3D Text", "text-in", "word", 14, 69, 366, 70, 0, 1.2, 0.03, 0, 1, "", "#FF8A3B", "spin"],
["3D Twist & Color Characters", "Text - 3D Text", "text-in", "char", 14, 60, 96, 70, 0, 1.68, 0.03, 0, 2, "", "#8A5A2B", "spin"],
["3D Blur Flip Up Random", "Text - 3D Text", "text-in", "char", 147, 9, 91, 130, 0, 1.32, 0.09, 1, 0, "ADBE Gaussian Blur 2", "#F5F0E6", "blur"],
["3D Character Lineup", "Text - 3D Text", "text-in", "line", -14, 140, 84, 70, 0, 0.96, 0.13, 0, 3, "", "#4D7CFF", "spin"],
["3D Falling Like Leaves", "Text - 3D Text", "text-in", "char", 7, -529, 93, 70, 0, 2.04, 0.03, 0, 2, "", "#2EE6A8", "spin"],
["3D Flip Over Heels", "Text - 3D Text", "text-in", "char", 14, 51, 186, 70, 0, 1.32, 0.03, 0, 0, "ADBE Transform", "#3BD1FF", "spin"],
["3D Fumble Up", "Text - 3D Text", "text-in", "char", -7, 131, 87, 70, 0, 2.04, 0.11, 0, 0, "", "#3BD1FF", "spin"],
["3D Ghost Landing", "Text - 3D Text", "text-in", "char", -14, 69, 84, 130, 0, 1.44, 0.03, 0, 1, "", "#FF8A3B", "blur"],
["3D Pop Forward Fadeout", "Text - 3D Text", "text-in", "char", 0, 60, 90, 50, 0, 1.2, 0.11, 0, 1, "", "#FF3B6B", "pop"],
["3D Pop Forward Unblur", "Text - 3D Text", "text-in", "char", 7, 60, 93, 130, 0, 1.2, 0.07, 0, 2, "ADBE Gaussian Blur 2", "#8A5A2B", "blur"],
["3D Take a Bow", "Text - 3D Text", "text-in", "char", 7, 51, 93, 70, 0, 1.68, 0.07, 0, 1, "", "#101820", "spin"],
["3D Triple Twist XYZ", "Text - 3D Text", "text-in", "char", 0, 51, 90, 70, 0, 0.6, 0.07, 0, 3, "", "#7CFF5B", "spin"],
["3D Tumble X and Turn", "Text - 3D Text", "text-in", "char", 7, 60, 273, 70, 0, 1.92, 0.13, 0, 3, "", "#4D7CFF", "spin"],
["3D Twisty Ribbons", "Text - 3D Text", "text-in", "char", 14, 60, 96, 70, 0, 1.2, 0.15, 0, 3, "", "#4D7CFF", "spin"],
["3D Unsteady Swing", "Text - 3D Text", "text-in", "char", 286, -180, 39, 70, 0, 1.44, 0.09, 0, 1, "", "#FF3B6B", "path"],
["3D Words Jump in XYZ", "Text - 3D Text", "text-in", "word", 14, 69, 96, 70, 0, 0.6, 0.11, 0, 1, "", "#FF8A3B", "spin"],
["3D Words Wiggles in XYZ", "Text - 3D Text", "text-in", "word", -7, 69, 87, 70, 0, 1.8, 0.03, 0, 1, "", "#FF8A3B", "wiggle"],
["Center Spiral", "Text - Animate In", "text-in", "char", 286, -171, 39, 100, 0, 1.68, 0.05, 0, 2, "", "#FFD23B", "path"],
["Characters Shuffle In", "Text - Animate In", "text-in", "char", 294, -9, -16, 100, 0, 0.72, 0.09, 1, 0, "", "#3BD1FF", "fade"],
["Decoder Fade In", "Text - Animate In", "text-in", "char", -147, -189, -91, 100, 0, 1.92, 0.05, 1, 0, "", "#3BD1FF", "scramble"],
["Drop In By Character", "Text - Animate In", "text-in", "char", 14, -511, 6, 100, 0, 2.04, 0.11, 0, 3, "", "#C0C8D8", "fade"],
["Espresso Eye Chart", "Text - Animate In", "text-in", "char", 14, 51, 6, 80, 0, 1.32, 0.15, 0, 3, "", "#7CFF5B", "pop"],
["Fade Up And Flip", "Text - Animate In", "text-in", "char", 7, 140, 273, 100, 0, 1.68, 0.07, 0, 2, "ADBE Transform", "#8A5A2B", "spin"],
["Fade Up Characters", "Text - Animate In", "text-in", "char", -14, 140, -6, 100, 0, 0.72, 0.13, 0, 3, "", "#4D7CFF", "fade"],
["Fade Up Lines", "Text - Animate In", "text-in", "line", -7, 149, -3, 100, 0, 0.6, 0.05, 0, 3, "", "#C0C8D8", "fade"],
["Fade Up Words", "Text - Animate In", "text-in", "word", 0, 131, 0, 100, 0, 1.44, 0.05, 0, 2, "", "#2EE6A8", "fade"],
["Fly In From Bottom", "Text - Animate In", "text-in", "char", -394, -520, -6, 100, 0, 1.44, 0.09, 0, 0, "", "#B36BFF", "slide"],
["Fly In With A Twist", "Text - Animate In", "text-in", "char", -373, -9, 3, 100, 0, 1.32, 0.03, 0, 0, "", "#3BD1FF", "slide"],
["Pop Buzz Words", "Text - Animate In", "text-in", "word", 7, 69, 3, 65, 0, 1.56, 0.05, 0, 2, "", "#FFD23B", "buzz"],
["Raining Characters In", "Text - Animate In", "text-in", "char", 7, -520, 3, 100, 0, 1.8, 0.03, 0, 1, "", "#FF3B6B", "fade"],
["Random Fade Up", "Text - Animate In", "text-in", "char", -147, -270, -69, 100, 0, 0.84, 0.03, 1, 2, "", "#8A5A2B", "fade"],
["Random Shuffle In", "Text - Animate In", "text-in", "char", -294, 189, 82, 100, 0, 0.84, 0.13, 1, 1, "", "#FF8A3B", "fade"],
["Random Word Shuffle In", "Text - Animate In", "text-in", "word", 147, -261, 25, 100, 0, 0.96, 0.03, 1, 2, "", "#FFD23B", "fade"],
["Slow Fade On", "Text - Animate In", "text-in", "char", -7, 69, -3, 100, 0, 3.02, 0.15, 0, 1, "", "#FF8A3B", "fade"],
["Smooth Move In", "Text - Animate In", "text-in", "char", -380, 0, 0, 100, 0, 1.92, 0.03, 0, 3, "", "#4D7CFF", "slide"],
["Spin In By Character", "Text - Animate In", "text-in", "char", 14, 51, 186, 100, 0, 0.84, 0.07, 0, 0, "", "#3BD1FF", "spin"],
["Spin In By Word", "Text - Animate In", "text-in", "word", 0, 69, 360, 100, 0, 0.96, 0.11, 0, 1, "", "#FF8A3B", "spin"],
["Straight In By Character", "Text - Animate In", "text-in", "char", -373, 9, 3, 100, 0, 1.92, 0.11, 0, 3, "", "#C0C8D8", "slide"],
["Straight In By Word", "Text - Animate In", "text-in", "word", -366, -9, 6, 100, 0, 0.84, 0.15, 0, 0, "", "#3BD1FF", "slide"],
["Straight In Multi-Line", "Text - Animate In", "text-in", "line", -380, 9, 0, 100, 0, 1.08, 0.11, 0, 0, "", "#F5F0E6", "slide"],
["Stretch In Each Line", "Text - Animate In", "text-in", "line", -7, 69, -3, 45, 0, 1.92, 0.05, 0, 3, "", "#C0C8D8", "stretch"],
["Stretch In Each Word", "Text - Animate In", "text-in", "word", 14, 51, 6, 45, 0, 0.96, 0.09, 0, 1, "", "#101820", "stretch"],
["Twirl On Each Line", "Text - Animate In", "text-in", "line", 14, 60, 276, 100, 0, 1.92, 0.15, 0, 2, "", "#8A5A2B", "spin"],
["Twirl On Each Word", "Text - Animate In", "text-in", "word", 14, 51, 186, 100, 0, 0.96, 0.09, 0, 0, "", "#3BD1FF", "spin"],
["Typewriter", "Text - Animate In", "text-in", "char", -14, 0, -6, 100, 0, 1.44, 0.05, 0, 0, "", "#B36BFF", "typewriter"],
["Wipe In To Center", "Text - Animate In", "text-in", "char", -394, -9, -6, 100, 0, 2.04, 0.15, 0, 2, "ADBE Linear Wipe", "#2EE6A8", "wipe"],
["Encoder Fade Out", "Text - Animate Out", "text-out", "char", 294, 9, 94, 100, 0, 0.96, 0.09, 1, 3, "", "#C0C8D8", "scramble"],
["Fade Out By Character", "Text - Animate Out", "text-out", "char", 14, 60, 6, 100, 0, 1.8, 0.05, 0, 0, "", "#B36BFF", "out"],
["Fade Out Slow", "Text - Animate Out", "text-out", "char", -14, 60, -6, 100, 0, 1.08, 0.05, 0, 1, "", "#FF3B6B", "out"],
["Raining Characters Out", "Text - Animate Out", "text-out", "char", 14, -520, 6, 100, 0, 0.72, 0.15, 0, 2, "", "#8A5A2B", "out"],
["Random Fly Off", "Text - Animate Out", "text-out", "char", -294, -9, 38, 100, 0, 1.8, 0.15, 1, 2, "", "#2EE6A8", "slide"],
["Random Word Fly Off", "Text - Animate Out", "text-out", "word", 147, -9, 47, 100, 0, 1.44, 0.03, 1, 3, "", "#7CFF5B", "slide"],
["Slide Off Right By Character", "Text - Animate Out", "text-out", "char", 434, -9, 6, 100, 0, 1.44, 0.07, 0, 0, "", "#3BD1FF", "slide"],
["Slide Off Right By Word", "Text - Animate Out", "text-out", "word", 406, -9, -6, 100, 0, 1.56, 0.03, 0, 3, "", "#7CFF5B", "slide"],
["Stretch Out Each Line", "Text - Animate Out", "text-out", "line", 7, 69, 3, 45, 0, 2.04, 0.03, 0, 1, "", "#FF8A3B", "stretch"],
["Stretch Out Each Word", "Text - Animate Out", "text-out", "word", -7, 69, -3, 45, 0, 0.6, 0.07, 0, 0, "", "#F5F0E6", "stretch"],
["Twirl Off Each Line", "Text - Animate Out", "text-out", "line", 0, 51, 180, 100, 0, 1.68, 0.11, 0, 1, "", "#101820", "spin"],
["Twirl Off Each Word", "Text - Animate Out", "text-out", "word", -14, 51, 174, 100, 0, 1.08, 0.13, 0, 1, "", "#101820", "spin"],
["Blur By Word", "Text - Blurs", "text-in", "word", 14, 51, 6, 130, 0, 1.2, 0.03, 0, 2, "ADBE Gaussian Blur 2", "#2EE6A8", "blur"],
["Bullet Train", "Text - Blurs", "text-in", "char", 253, -529, -3, 130, 0, 1.32, 0.05, 0, 2, "", "#2EE6A8", "blur"],
["Evaporate", "Text - Blurs", "text-in", "char", 0, 60, 0, 130, 0, 1.32, 0.07, 0, 0, "", "#B36BFF", "blur"],
["Foggy", "Text - Blurs", "text-in", "char", -14, 51, -6, 130, 0, 2.04, 0.03, 0, 3, "ADBE Fractal Noise", "#7CFF5B", "blur"],
["Jiggy", "Text - Blurs", "text-in", "char", 14, 69, 6, 100, 0, 2.04, 0.03, 0, 2, "", "#FFD23B", "wiggle"],
["Transporter", "Text - Blurs", "text-in", "char", 274, 51, 6, 130, 0, 1.8, 0.09, 0, 3, "", "#7CFF5B", "blur"],
["Clockwise", "Text - Curves and Spins", "text-in", "char", -14, 69, -6, 100, 0, 1.08, 0.07, 0, 2, "", "#FFD23B", "fade"],
["Counterclockwise", "Text - Curves and Spins", "text-in", "char", 7, 69, 3, 100, 0, 0.72, 0.09, 0, 3, "", "#C0C8D8", "fade"],
["Criss Cross", "Text - Curves and Spins", "text-in", "char", 14, 69, 6, 100, 0, 1.32, 0.13, 0, 3, "", "#C0C8D8", "fade"],
["Curve Up", "Text - Curves and Spins", "text-in", "char", 307, -180, 48, 100, 0, 1.2, 0.09, 0, 0, "", "#B36BFF", "path"],
["Downward Spiral", "Text - Curves and Spins", "text-in", "char", 314, -189, 51, 100, 0, 0.84, 0.07, 0, 0, "", "#3BD1FF", "path"],
["Figure Eight", "Text - Curves and Spins", "text-in", "char", 286, -189, 39, 100, 0, 1.68, 0.11, 0, 3, "", "#7CFF5B", "path"],
["Helix", "Text - Curves and Spins", "text-in", "char", 300, -171, 45, 100, 0, 1.08, 0.11, 0, 0, "", "#F5F0E6", "path"],
["Loop de Loop", "Text - Curves and Spins", "text-in", "char", 293, -171, 42, 100, 0, 1.32, 0.07, 0, 2, "", "#FFD23B", "path"],
["Newton", "Text - Curves and Spins", "text-in", "char", 7, 51, 3, 100, 0, 1.32, 0.09, 0, 0, "", "#3BD1FF", "fade"],
["Orbit", "Text - Curves and Spins", "text-in", "char", 314, -189, 51, 100, 0, 1.56, 0.15, 0, 0, "ADBE Circle", "#3BD1FF", "path"],
["Pendulum", "Text - Curves and Spins", "text-in", "char", 314, -189, 51, 100, 0, 1.08, 0.03, 0, 1, "", "#101820", "path"],
["Pinwheel", "Text - Curves and Spins", "text-in", "char", 7, 51, 3, 100, 0, 1.2, 0.03, 0, 3, "", "#7CFF5B", "fade"],
["Spiral In", "Text - Curves and Spins", "text-in", "char", 286, -171, 39, 100, 0, 1.56, 0.03, 0, 3, "", "#C0C8D8", "path"],
["Spiral Out", "Text - Curves and Spins", "text-in", "char", 300, -180, 45, 100, 0, 0.84, 0.11, 0, 1, "", "#FF3B6B", "path"],
["Swing", "Text - Curves and Spins", "text-in", "char", 314, -171, 51, 100, 0, 0.6, 0.11, 0, 0, "", "#F5F0E6", "path"],
["Tornado", "Text - Curves and Spins", "text-in", "char", 307, -171, 48, 100, 0, 0.72, 0.15, 0, 0, "", "#F5F0E6", "path"],
["Twirl", "Text - Curves and Spins", "text-in", "char", 7, 51, 183, 100, 0, 1.68, 0.07, 0, 2, "", "#2EE6A8", "spin"],
["Vortex", "Text - Curves and Spins", "text-in", "char", 307, -180, 48, 100, 0, 1.08, 0.15, 0, 3, "", "#4D7CFF", "path"],
["Whirl In", "Text - Curves and Spins", "text-in", "char", 300, -189, 45, 100, 0, 0.6, 0.15, 0, 3, "", "#7CFF5B", "path"],
["Buzz Words", "Text - Expressions", "behavior", "word", 14, 69, 6, 100, 0, 0.72, 0.09, 0, 3, "", "#C0C8D8", "buzz"],
["Current Time Format", "Text - Expressions", "behavior", "layer", 0, 51, 0, 100, 0, 0.84, 0.05, 0, 1, "", "#101820", "timecode"],
["Frame Number", "Text - Expressions", "behavior", "layer", 0, 69, 0, 100, 0, 1.56, 0.03, 0, 3, "", "#C0C8D8", "framenum"],
["Jitter", "Text - Expressions", "behavior", "layer", -7, 60, -3, 100, 0, 1.32, 0.07, 0, 2, "", "#8A5A2B", "wiggle"],
["Random Number", "Text - Expressions", "behavior", "layer", 0, 180, 0, 100, 0, 1.56, 0.13, 1, 2, "", "#8A5A2B", "randnum"],
["Timecode", "Text - Expressions", "behavior", "layer", 0, 60, 0, 100, 0, 1.56, 0.07, 0, 0, "", "#B36BFF", "timecode"],
["Wiggle Text", "Text - Expressions", "behavior", "layer", -7, 51, -3, 100, 0, 1.8, 0.13, 0, 2, "", "#2EE6A8", "wiggle"],
["Cycle Fill Hue", "Text - Fill and Stroke", "text-in", "char", 14, 40, 6, 100, 0, 1.08, 0.15, 0, 0, "ADBE Fill", "#B36BFF", "stroke"],
["Fill Color Wipe", "Text - Fill and Stroke", "text-in", "char", -394, 40, -6, 100, 0, 1.08, 0.07, 0, 0, "ADBE Linear Wipe", "#B36BFF", "stroke"],
["Fill Each Down", "Text - Fill and Stroke", "text-in", "char", -7, 31, -3, 100, 0, 1.2, 0.05, 0, 0, "ADBE Fill", "#3BD1FF", "stroke"],
["Stroke Color Wipe", "Text - Fill and Stroke", "text-in", "char", -387, 49, -3, 100, 0, 2.04, 0.09, 0, 3, "ADBE Linear Wipe", "#C0C8D8", "stroke"],
["Stroke Each Down", "Text - Fill and Stroke", "text-in", "char", 14, 31, 6, 100, 0, 1.08, 0.09, 0, 3, "ADBE Stroke", "#7CFF5B", "stroke"],
["Stroke Ease Down", "Text - Fill and Stroke", "text-in", "char", 14, 31, 6, 100, 0, 1.32, 0.09, 0, 1, "ADBE Stroke", "#101820", "stroke"],
["Stroke Each Up", "Text - Fill and Stroke", "text-in", "char", -7, 49, -3, 100, 0, 1.56, 0.13, 0, 3, "ADBE Stroke", "#C0C8D8", "stroke"],
["Stroke Width Pulse", "Text - Fill and Stroke", "text-in", "char", 0, 49, 0, 100, 0, 1.44, 0.03, 0, 0, "ADBE Stroke", "#F5F0E6", "stroke"],
["Fill and Stroke", "Text - Fill and Stroke", "text-in", "char", -14, 31, -6, 100, 0, 1.08, 0.05, 0, 2, "ADBE Stroke", "#2EE6A8", "stroke"],
["Gradient Fill Sweep", "Text - Fill and Stroke", "text-in", "char", 14, 49, 6, 100, 0, 1.56, 0.03, 0, 0, "ADBE Fill", "#F5F0E6", "stroke"],
["Outline Reveal", "Text - Fill and Stroke", "text-in", "line", -7, 60, -3, 100, 0, 0.6, 0.15, 0, 1, "", "#FF3B6B", "out"],
["Black Circle", "Text - Graphical", "text-in", "char", 300, -180, 45, 100, 0, 1.2, 0.11, 0, 2, "", "#8A5A2B", "path"],
["Dropler", "Text - Graphical", "text-in", "char", 7, -520, 3, 100, 0, 1.2, 0.09, 0, 3, "", "#4D7CFF", "fade"],
["Red Circle", "Text - Graphical", "text-in", "char", 286, -180, 39, 100, 0, 1.68, 0.11, 0, 1, "", "#FF3B6B", "path"],
["Shadow", "Text - Graphical", "text-in", "char", 0, 51, 0, 100, 0, 0.6, 0.15, 0, 3, "ADBE Drop Shadow", "#7CFF5B", "fade"],
["Underscore", "Text - Graphical", "text-in", "char", 14, 40, 6, 100, 0, 0.6, 0.07, 0, 1, "", "#FF3B6B", "stroke"],
["Box Highlight", "Text - Graphical", "text-in", "char", -14, 51, -6, 100, 0, 1.44, 0.05, 0, 3, "", "#7CFF5B", "fade"],
["Circle Reveal", "Text - Graphical", "text-in", "char", 307, -189, 48, 100, 0, 1.44, 0.05, 0, 1, "", "#101820", "path"],
["Line Draw", "Text - Graphical", "text-in", "line", -14, 40, -6, 100, 0, 0.96, 0.15, 0, 0, "", "#B36BFF", "stroke"],
["Broadway", "Text - Lights and Optical", "text-in", "char", 14, 51, 6, 100, 0, 0.6, 0.13, 0, 0, "ADBE Glow", "#3BD1FF", "flicker"],
["Flash", "Text - Lights and Optical", "text-in", "char", 0, 51, 0, 100, 0, 0.35, 0.11, 0, 1, "ADBE Exposure", "#101820", "flicker"],
["Flicker", "Text - Lights and Optical", "text-in", "char", -14, 69, -6, 100, 0, 0.84, 0.15, 0, 1, "ADBE Exposure", "#FF8A3B", "flicker"],
["Flicker Exposure", "Text - Lights and Optical", "text-in", "char", -14, 51, -6, 100, 0, 2.04, 0.15, 0, 3, "ADBE Exposure", "#7CFF5B", "flicker"],
["Light Sweep", "Text - Lights and Optical", "text-in", "char", -7, 60, -3, 100, 0, 1.68, 0.13, 0, 3, "", "#4D7CFF", "fade"],
["Neon Glow", "Text - Lights and Optical", "text-in", "char", -14, 69, -6, 100, 0, 1.56, 0.15, 0, 1, "ADBE Glow", "#FF8A3B", "fade"],
["Spotlight", "Text - Lights and Optical", "text-in", "char", -14, 60, -6, 100, 0, 0.84, 0.15, 0, 3, "ADBE Spotlight", "#4D7CFF", "fade"],
["Assembly Line", "Text - Mechanical", "text-in", "line", -14, 69, -6, 100, 0, 1.44, 0.03, 0, 0, "", "#F5F0E6", "fade"],
["Circuit Board", "Text - Mechanical", "text-in", "char", 0, 69, 0, 100, 0, 0.96, 0.11, 0, 1, "ADBE Grid", "#FF8A3B", "fade"],
["Clockwork", "Text - Mechanical", "text-in", "char", 7, 60, 3, 100, 0, 2.04, 0.15, 0, 0, "", "#B36BFF", "fade"],
["Conveyor Belt", "Text - Mechanical", "text-in", "char", 14, 60, 6, 100, 0, 1.92, 0.03, 0, 1, "", "#FF3B6B", "fade"],
["Gear Train", "Text - Mechanical", "text-in", "char", 14, -511, 6, 100, 0, 2.04, 0.09, 0, 2, "", "#FFD23B", "fade"],
["Karate Chop", "Text - Mechanical", "text-in", "char", -7, 51, -3, 100, 0, 1.08, 0.09, 0, 1, "", "#101820", "fade"],
["Pipes", "Text - Mechanical", "text-in", "char", 14, 69, 6, 100, 0, 0.96, 0.15, 0, 1, "", "#FF8A3B", "fade"],
["Pistons", "Text - Mechanical", "text-in", "char", -7, 51, -3, 100, 0, 1.32, 0.07, 0, 2, "", "#2EE6A8", "fade"],
["Ratchet", "Text - Mechanical", "text-in", "char", -14, 69, -6, 100, 0, 1.56, 0.11, 0, 2, "", "#FFD23B", "fade"],
["Reel To Reel", "Text - Mechanical", "text-in", "char", 7, 60, 3, 100, 0, 1.2, 0.13, 0, 0, "", "#B36BFF", "fade"],
["Robot Arm", "Text - Mechanical", "text-in", "char", 14, 60, 6, 100, 0, 1.8, 0.05, 0, 3, "", "#4D7CFF", "fade"],
["Stamp In", "Text - Mechanical", "text-in", "char", -7, 51, -3, 100, 0, 1.2, 0.13, 0, 3, "", "#7CFF5B", "fade"],
["Ticker Tape", "Text - Mechanical", "text-in", "char", 7, 69, 3, 100, 0, 0.96, 0.05, 0, 2, "", "#FFD23B", "fade"],
["Typewriter Mechanical", "Text - Mechanical", "text-in", "char", 14, 0, 6, 100, 0, 1.56, 0.15, 0, 2, "", "#8A5A2B", "typewriter"],
["Grid Snap", "Text - Mechanical", "text-in", "char", 0, 51, 0, 100, 0, 2.04, 0.11, 0, 1, "", "#101820", "fade"],
["Hammer Down", "Text - Mechanical", "text-in", "char", -14, 69, -6, 100, 0, 1.08, 0.15, 0, 0, "", "#F5F0E6", "fade"],
["Lever Pull", "Text - Mechanical", "text-in", "char", -7, 51, -3, 100, 0, 0.72, 0.13, 0, 2, "", "#2EE6A8", "fade"],
["Motor Start", "Text - Mechanical", "text-in", "char", 0, 60, 0, 100, 0, 1.8, 0.03, 0, 3, "", "#4D7CFF", "fade"],
["Switch Flip", "Text - Mechanical", "text-in", "char", 0, 69, 360, 100, 0, 1.08, 0.09, 0, 3, "ADBE Transform", "#C0C8D8", "spin"],
["Valve Turn", "Text - Mechanical", "text-in", "char", 0, 51, 0, 100, 0, 1.56, 0.05, 0, 3, "", "#7CFF5B", "fade"],
["Blur Glitch", "Text - Miscellaneous", "text-in", "char", 14, 51, 6, 130, 0, 1.68, 0.15, 0, 3, "ADBE Gaussian Blur 2", "#7CFF5B", "blur"],
["Explosion", "Text - Miscellaneous", "text-in", "char", 0, 60, 0, 100, 0, 1.68, 0.07, 0, 1, "", "#FF3B6B", "fade"],
["Opacity Flicker In", "Text - Miscellaneous", "text-in", "char", 7, 60, 3, 100, 0, 1.44, 0.07, 0, 0, "ADBE Exposure", "#B36BFF", "flicker"],
["Opacity Flicker Out", "Text - Miscellaneous", "text-in", "char", 14, 51, 6, 100, 0, 0.72, 0.03, 0, 2, "ADBE Exposure", "#2EE6A8", "flicker"],
["Random Scale In", "Text - Miscellaneous", "text-in", "char", -294, -171, 16, 20, 0, 1.8, 0.05, 1, 2, "", "#FFD23B", "pop"],
["Scale Flicker", "Text - Miscellaneous", "text-in", "char", 0, 60, 0, 50, 0, 1.56, 0.11, 0, 0, "ADBE Exposure", "#B36BFF", "flicker"],
["Shake In", "Text - Miscellaneous", "text-in", "char", -14, 51, -6, 100, 0, 1.92, 0.11, 0, 3, "", "#7CFF5B", "wiggle"],
["Stretch and Squash", "Text - Miscellaneous", "text-in", "char", 14, 51, 6, 45, 0, 1.08, 0.09, 0, 3, "", "#7CFF5B", "stretch"],
["Wave In", "Text - Miscellaneous", "text-in", "char", 14, 69, 6, 100, 0, 1.44, 0.05, 0, 3, "", "#C0C8D8", "wiggle"],
["Zoom Blur In", "Text - Miscellaneous", "text-in", "char", -7, 60, -3, 130, 0, 0.6, 0.05, 0, 2, "ADBE Gaussian Blur 2", "#8A5A2B", "blur"],
["Drop Shadow Pop", "Text - Miscellaneous", "text-in", "char", -14, -520, -6, 20, 0, 1.68, 0.13, 0, 1, "ADBE Drop Shadow", "#FF3B6B", "pop"],
["Echo Trail", "Text - Miscellaneous", "text-in", "char", 7, 51, 3, 100, 0, 1.08, 0.03, 0, 2, "ADBE Echo", "#2EE6A8", "fade"],
["Ghost In", "Text - Miscellaneous", "text-in", "char", -14, 60, -6, 130, 0, 1.56, 0.15, 0, 0, "", "#B36BFF", "blur"],
["Mirror In", "Text - Miscellaneous", "text-in", "char", -7, 60, -3, 100, 0, 1.32, 0.09, 0, 2, "ADBE Mirror", "#8A5A2B", "fade"],
["Pixelate In", "Text - Miscellaneous", "text-in", "char", -7, 51, -3, 100, 0, 0.6, 0.13, 0, 1, "ADBE Mosaic", "#101820", "fade"],
["RGB Split In", "Text - Miscellaneous", "text-in", "char", -14, 60, -6, 100, 0, 1.8, 0.11, 0, 2, "ADBE Channel Mixer", "#8A5A2B", "fade"],
["Alternate Lines", "Text - Multi-Line", "text-in", "line", -14, 60, -6, 100, 0, 1.56, 0.15, 0, 3, "", "#4D7CFF", "fade"],
["Cascade Lines", "Text - Multi-Line", "text-in", "line", -7, 51, -3, 100, 0, 1.92, 0.05, 0, 2, "", "#2EE6A8", "fade"],
["Drop Lines", "Text - Multi-Line", "text-in", "line", -7, -529, -3, 100, 0, 1.08, 0.11, 0, 3, "", "#7CFF5B", "fade"],
["Fade Lines", "Text - Multi-Line", "text-in", "line", 0, 51, 0, 100, 0, 1.32, 0.11, 0, 1, "", "#101820", "fade"],
["Slide Lines In", "Text - Multi-Line", "text-in", "line", -366, -9, 6, 100, 0, 1.56, 0.03, 0, 2, "", "#2EE6A8", "slide"],
["Stack Left", "Text - Multi-Line", "text-in", "char", -413, 60, 3, 100, 0, 1.92, 0.13, 0, 2, "", "#8A5A2B", "fade"],
["Stack Right", "Text - Multi-Line", "text-in", "char", 406, 69, -6, 100, 0, 1.92, 0.13, 0, 3, "", "#C0C8D8", "fade"],
["Stack Right Left", "Text - Multi-Line", "text-in", "char", 406, 69, -6, 100, 0, 1.92, 0.09, 0, 0, "", "#F5F0E6", "fade"],
["Word Processor", "Text - Multi-Line", "text-in", "word", 7, 9, 3, 100, 0, 2.04, 0.09, 0, 0, "", "#F5F0E6", "typewriter"],
["Zigzag Lines", "Text - Multi-Line", "text-in", "line", 14, 51, 6, 100, 0, 0.6, 0.05, 0, 2, "", "#2EE6A8", "fade"],
["Lines From Center", "Text - Multi-Line", "text-in", "line", -14, 60, -6, 100, 0, 1.56, 0.07, 0, 2, "", "#8A5A2B", "fade"],
["Lines From Edges", "Text - Multi-Line", "text-in", "line", 7, 69, 3, 100, 0, 1.2, 0.07, 0, 3, "", "#C0C8D8", "fade"],
["Paragraph Rise", "Text - Multi-Line", "text-in", "char", -14, 149, -6, 100, 0, 0.72, 0.07, 0, 1, "", "#FF8A3B", "fade"],
["Two Line Swap", "Text - Multi-Line", "text-in", "line", -14, 69, -6, 100, 0, 0.72, 0.11, 0, 0, "", "#F5F0E6", "fade"],
["Bloom Flower", "Text - Organic", "text-in", "char", 0, 60, 0, 100, 0, 1.44, 0.13, 0, 0, "ADBE Glow", "#B36BFF", "fade"],
["Breeze", "Text - Organic", "text-in", "char", -14, 51, -6, 100, 0, 1.8, 0.13, 0, 2, "", "#2EE6A8", "fade"],
["Droplet", "Text - Organic", "text-in", "char", 0, -529, 0, 100, 0, 1.56, 0.07, 0, 1, "", "#101820", "fade"],
["Fireflies", "Text - Organic", "text-in", "char", 14, 60, 6, 100, 0, 1.68, 0.09, 0, 1, "", "#FF3B6B", "fade"],
["Float Up", "Text - Organic", "text-in", "char", -14, 149, -6, 100, 0, 1.68, 0.13, 0, 2, "", "#FFD23B", "fade"],
["Grow", "Text - Organic", "text-in", "char", 7, 51, 3, 65, 0, 2.04, 0.13, 0, 0, "", "#3BD1FF", "pop"],
["Horsefly", "Text - Organic", "text-in", "char", -366, -9, 6, 100, 0, 1.44, 0.07, 0, 0, "", "#3BD1FF", "slide"],
["Inch Worm", "Text - Organic", "text-in", "char", 14, 60, 6, 100, 0, 0.6, 0.09, 0, 0, "", "#B36BFF", "fade"],
["Jelly", "Text - Organic", "text-in", "char", -7, 60, -3, 45, 0, 1.44, 0.15, 0, 0, "", "#B36BFF", "stretch"],
["Leaves Falling", "Text - Organic", "text-in", "char", 14, -520, 6, 100, 0, 0.96, 0.11, 0, 1, "", "#FF3B6B", "fade"],
["Rain Down", "Text - Organic", "text-in", "char", 7, -529, 3, 100, 0, 1.08, 0.03, 0, 0, "", "#3BD1FF", "fade"],
["Ripple", "Text - Organic", "text-in", "char", 14, 69, 6, 100, 0, 0.84, 0.09, 0, 3, "", "#C0C8D8", "fade"],
["Sprouts", "Text - Organic", "text-in", "char", 0, 60, 0, 100, 0, 1.8, 0.13, 0, 0, "", "#B36BFF", "out"],
["Vine Grow", "Text - Organic", "text-in", "char", 7, 60, 3, 65, 0, 0.6, 0.07, 0, 1, "", "#FF3B6B", "pop"],
["Wave Motion", "Text - Organic", "text-in", "char", -7, 60, -3, 100, 0, 1.2, 0.13, 0, 3, "", "#4D7CFF", "wiggle"],
["Wilt", "Text - Organic", "text-in", "char", 14, 60, 6, 100, 0, 1.44, 0.09, 0, 0, "", "#B36BFF", "fade"],
["Bubble Rise", "Text - Organic", "text-in", "char", 14, 149, 6, 100, 0, 1.56, 0.03, 0, 0, "", "#F5F0E6", "fade"],
["Cloud Drift", "Text - Organic", "text-in", "char", 7, 69, 3, 100, 0, 1.68, 0.15, 0, 3, "", "#C0C8D8", "fade"],
["Seed Scatter", "Text - Organic", "text-in", "char", 0, 60, 0, 100, 0, 0.72, 0.05, 0, 0, "", "#B36BFF", "fade"],
["Tide In", "Text - Organic", "text-in", "char", 0, 51, 0, 100, 0, 0.96, 0.15, 0, 1, "", "#101820", "fade"],
["360 Loop", "Text - Paths", "text-in", "char", 314, -171, 51, 100, 0, 1.44, 0.05, 0, 2, "", "#FFD23B", "path"],
["Antelope", "Text - Paths", "text-in", "char", 286, -171, 39, 100, 0, 1.8, 0.15, 0, 0, "", "#F5F0E6", "path"],
["Ants", "Text - Paths", "text-in", "char", 7, 69, 3, 100, 0, 0.84, 0.13, 0, 0, "", "#F5F0E6", "fade"],
["Back Stage", "Text - Paths", "text-in", "char", 14, 60, 6, 100, 0, 0.96, 0.11, 0, 3, "", "#4D7CFF", "fade"],
["Balance", "Text - Paths", "text-in", "char", 7, 51, 3, 100, 0, 0.72, 0.05, 0, 0, "", "#3BD1FF", "fade"],
["Balloon Man", "Text - Paths", "text-in", "char", 314, -171, 51, 100, 0, 1.8, 0.05, 0, 2, "", "#FFD23B", "path"],
["Balloon", "Text - Paths", "text-in", "char", 307, -189, 48, 100, 0, 1.8, 0.05, 0, 3, "", "#7CFF5B", "path"],
["Bouncing", "Text - Paths", "text-in", "char", -14, -320, -6, 100, 0, 0.72, 0.07, 0, 3, "", "#4D7CFF", "bounce"],
["Bubble Pop", "Text - Paths", "text-in", "char", 0, 69, 0, 50, 0, 1.68, 0.13, 0, 3, "", "#C0C8D8", "pop"],
["Bump And Slide On", "Text - Paths", "text-in", "char", -394, 9, -6, 100, 0, 1.92, 0.09, 0, 1, "", "#FF8A3B", "slide"],
["Centipede", "Text - Paths", "text-in", "char", 307, -171, 48, 100, 0, 1.68, 0.15, 0, 1, "", "#FF8A3B", "path"],
["Double Spiral", "Text - Paths", "text-in", "char", 293, -189, 42, 100, 0, 0.96, 0.15, 0, 1, "", "#101820", "path"],
["Down And Out", "Text - Paths", "text-in", "char", 14, 69, 6, 100, 0, 2.04, 0.13, 0, 1, "", "#FF8A3B", "out"],
["Downhill Slide Off", "Text - Paths", "text-in", "char", -387, -9, -3, 100, 0, 1.32, 0.07, 0, 1, "", "#101820", "slide"],
["Downhill Slide On", "Text - Paths", "text-in", "char", -394, -9, -6, 100, 0, 1.32, 0.05, 0, 1, "", "#101820", "slide"],
["Frenzy", "Text - Paths", "text-in", "char", 294, -279, -82, 100, 0, 1.08, 0.03, 1, 2, "", "#2EE6A8", "fade"],
["Hurdles", "Text - Paths", "text-in", "char", -7, -311, -3, 100, 0, 1.08, 0.13, 0, 3, "", "#C0C8D8", "bounce"],
["Loop On And Off", "Text - Paths", "text-in", "char", 307, -171, 48, 100, 0, 1.32, 0.03, 0, 1, "", "#FF8A3B", "path"],
["Lyrical", "Text - Paths", "text-in", "char", 7, 51, 3, 100, 0, 1.8, 0.11, 0, 0, "", "#3BD1FF", "fade"],
["Organism", "Text - Paths", "text-in", "char", 7, 60, 3, 100, 0, 1.2, 0.07, 0, 1, "", "#FF3B6B", "fade"],
["Paper Clip", "Text - Paths", "text-in", "char", 14, 51, 6, 100, 0, 1.2, 0.09, 0, 0, "", "#3BD1FF", "fade"],
["Raquetball", "Text - Paths", "text-in", "char", 0, 69, 0, 100, 0, 1.56, 0.13, 0, 3, "", "#C0C8D8", "fade"],
["Rat Nest", "Text - Paths", "text-in", "char", 7, 51, 3, 100, 0, 0.84, 0.03, 0, 1, "", "#101820", "fade"],
["Back Flip", "Text - Rotation", "text-in", "char", -7, 51, 177, 100, 0, 0.6, 0.05, 0, 0, "ADBE Transform", "#3BD1FF", "spin"],
["Cartwheel", "Text - Rotation", "text-in", "char", 7, 69, 363, 100, 0, 0.96, 0.07, 0, 2, "", "#FFD23B", "spin"],
["Flip In", "Text - Rotation", "text-in", "char", 0, 60, 270, 100, 0, 0.84, 0.15, 0, 1, "ADBE Transform", "#FF3B6B", "spin"],
["Forward Roll", "Text - Rotation", "text-in", "char", 7, 51, 183, 100, 0, 1.92, 0.15, 0, 1, "", "#101820", "spin"],
["Pinwheel Rotate", "Text - Rotation", "text-in", "char", 7, 60, 273, 100, 0, 1.56, 0.07, 0, 2, "", "#8A5A2B", "spin"],
["Rotate In By Character", "Text - Rotation", "text-in", "char", -7, 69, 357, 100, 0, 1.08, 0.13, 0, 2, "", "#FFD23B", "spin"],
["Rotate Out By Character", "Text - Rotation", "text-in", "char", -7, 60, 267, 100, 0, 0.6, 0.03, 0, 2, "", "#8A5A2B", "spin"],
["Somersault", "Text - Rotation", "text-in", "char", 14, 69, 6, 100, 0, 1.8, 0.05, 0, 1, "", "#FF8A3B", "fade"],
["Spin In", "Text - Rotation", "text-in", "char", -14, 60, 264, 100, 0, 1.8, 0.09, 0, 3, "", "#4D7CFF", "spin"],
["Tumble In", "Text - Rotation", "text-in", "char", 7, 60, 273, 100, 0, 1.32, 0.11, 0, 2, "", "#8A5A2B", "spin"],
["Decrease Scale", "Text - Scale", "text-in", "char", -7, 60, -3, 35, 0, 0.96, 0.09, 0, 3, "", "#4D7CFF", "pop"],
["Grow In", "Text - Scale", "text-in", "char", -7, 69, -3, 35, 0, 1.32, 0.09, 0, 0, "", "#F5F0E6", "pop"],
["Increase Scale", "Text - Scale", "text-in", "char", 0, 51, 0, 50, 0, 1.08, 0.03, 0, 3, "", "#7CFF5B", "pop"],
["Large Scale", "Text - Scale", "text-in", "char", 7, 69, 3, 65, 0, 0.84, 0.05, 0, 0, "", "#F5F0E6", "pop"],
["Pop Scale", "Text - Scale", "text-in", "char", 7, 51, 3, 65, 0, 0.72, 0.13, 0, 2, "", "#2EE6A8", "pop"],
["Shrink In", "Text - Scale", "text-in", "char", 7, 69, 3, 100, 0, 0.96, 0.07, 0, 0, "", "#F5F0E6", "fade"],
["Small Scale", "Text - Scale", "text-in", "char", -14, 60, -6, 20, 0, 1.92, 0.15, 0, 1, "", "#FF3B6B", "pop"],
["Squash In", "Text - Scale", "text-in", "char", -14, 69, -6, 45, 0, 1.32, 0.13, 0, 3, "", "#C0C8D8", "stretch"],
["Stretch Scale", "Text - Scale", "text-in", "char", -7, 69, -3, 45, 0, 1.92, 0.11, 0, 2, "", "#FFD23B", "stretch"],
["Zoom In", "Text - Scale", "text-in", "char", 14, 69, 6, 80, 0, 0.96, 0.09, 0, 3, "", "#C0C8D8", "pop"],
["Zoom Out", "Text - Scale", "text-in", "char", 7, 69, 3, 65, 0, 1.2, 0.11, 0, 2, "", "#FFD23B", "pop"],
["Decrease Tracking", "Text - Tracking", "text-in", "char", 134, 9, 6, 100, 0, 0.6, 0.15, 0, 2, "", "#FFD23B", "tracking"],
["Expand Tracking", "Text - Tracking", "text-in", "char", 127, 0, 3, 100, 0, 1.08, 0.13, 0, 3, "", "#4D7CFF", "tracking"],
["Increase Tracking", "Text - Tracking", "text-in", "char", 134, 9, 6, 100, 0, 0.84, 0.15, 0, 1, "", "#FF8A3B", "tracking"],
["Kern In", "Text - Tracking", "text-in", "char", 127, 9, 3, 100, 0, 1.56, 0.05, 0, 1, "", "#FF8A3B", "tracking"],
["Kern Out", "Text - Tracking", "text-in", "char", 127, 0, 3, 100, 0, 1.44, 0.11, 0, 1, "", "#FF3B6B", "tracking"],
["Letter Spacing In", "Text - Tracking", "text-in", "char", 134, -9, 6, 100, 0, 1.44, 0.03, 0, 1, "", "#101820", "tracking"],
["Letter Spacing Out", "Text - Tracking", "text-in", "char", 120, 9, 0, 100, 0, 0.6, 0.11, 0, 3, "", "#C0C8D8", "tracking"],
["Tighten Tracking", "Text - Tracking", "text-in", "char", 134, 0, 6, 100, 0, 1.92, 0.13, 0, 0, "", "#B36BFF", "tracking"],
["Tracking In", "Text - Tracking", "text-in", "char", 127, 9, 3, 100, 0, 0.96, 0.13, 0, 2, "", "#FFD23B", "tracking"],
["Tracking Out", "Text - Tracking", "text-in", "char", 120, 9, 0, 100, 0, 2.04, 0.07, 0, 0, "", "#F5F0E6", "tracking"],
["Dissolve - vapor", "Transitions - Dissolves", "transition", "layer", 0, 69, 0, 100, 0, 1.32, 0.13, 0, 2, "ADBE Block Dissolve", "#FFD23B", "transition"],
["Dissolve - dither", "Transitions - Dissolves", "transition", "layer", 14, 69, 6, 100, 0, 1.08, 0.03, 0, 2, "ADBE Block Dissolve", "#FFD23B", "transition"],
["Dissolve - ripple", "Transitions - Dissolves", "transition", "layer", -7, 51, -3, 100, 0, 1.68, 0.03, 0, 0, "ADBE Block Dissolve", "#3BD1FF", "transition"],
["Dissolve - unmelt", "Transitions - Dissolves", "transition", "layer", 7, 69, 3, 100, 0, 0.72, 0.05, 0, 1, "ADBE Block Dissolve", "#FF8A3B", "transition"],
["Dissolve - block", "Transitions - Dissolves", "transition", "layer", 0, 69, 0, 100, 0, 1.08, 0.03, 0, 1, "ADBE Block Dissolve", "#FF8A3B", "transition"],
["Dissolve - noise", "Transitions - Dissolves", "transition", "layer", 7, 51, 3, 100, 0, 1.32, 0.07, 0, 0, "ADBE Block Dissolve", "#3BD1FF", "transition"],
["Fade - dip to black", "Transitions - Dissolves", "transition", "layer", 7, 51, 3, 100, 0, 0.84, 0.05, 0, 0, "", "#3BD1FF", "transition"],
["Fade - dip to white", "Transitions - Dissolves", "transition", "layer", 14, 51, 6, 100, 0, 1.92, 0.15, 0, 1, "", "#101820", "transition"],
["Fade - flash to color", "Transitions - Dissolves", "transition", "layer", -7, 60, -3, 100, 0, 0.35, 0.15, 0, 0, "ADBE Exposure", "#B36BFF", "transition"],
["Boxes - dissolve", "Transitions - Dissolves", "transition", "layer", 0, 51, 0, 100, 0, 1.2, 0.09, 0, 3, "ADBE Block Dissolve", "#7CFF5B", "transition"],
["Ovals - dissolve", "Transitions - Dissolves", "transition", "layer", 7, 51, 3, 100, 0, 0.6, 0.07, 0, 0, "ADBE Block Dissolve", "#3BD1FF", "transition"],
["Concentric - dissolve", "Transitions - Dissolves", "transition", "layer", -14, 60, -6, 100, 0, 1.56, 0.09, 0, 3, "ADBE Block Dissolve", "#4D7CFF", "transition"],
["Inky Dissolve", "Transitions - Dissolves", "transition", "layer", 7, 60, 3, 100, 0, 0.6, 0.13, 0, 3, "ADBE Block Dissolve", "#4D7CFF", "transition"],
["Pixelated Dissolve", "Transitions - Dissolves", "transition", "layer", 0, 51, 0, 100, 0, 1.92, 0.07, 0, 2, "ADBE Block Dissolve", "#2EE6A8", "transition"],
["Blur Dissolve", "Transitions - Dissolves", "transition", "layer", 14, 60, 6, 130, 0, 1.2, 0.09, 0, 0, "ADBE Gaussian Blur 2", "#B36BFF", "transition"],
["Gradient Dissolve", "Transitions - Dissolves", "transition", "layer", 7, 51, 3, 100, 0, 0.72, 0.11, 0, 1, "ADBE Block Dissolve", "#101820", "transition"],
["Fly to Inset", "Transitions - Movement", "transition", "layer", -380, -9, 0, 100, 0, 1.08, 0.03, 0, 3, "ADBE Drop Shadow", "#7CFF5B", "transition"],
["Fly from Inset", "Transitions - Movement", "transition", "layer", -373, 9, 3, 100, 0, 2.04, 0.05, 0, 1, "ADBE Drop Shadow", "#FF8A3B", "transition"],
["Stretch - horizontal", "Transitions - Movement", "transition", "layer", 14, 69, 6, 45, 0, 0.84, 0.03, 0, 2, "", "#FFD23B", "transition"],
["Stretch - vertical", "Transitions - Movement", "transition", "layer", -14, 51, -6, 45, 0, 1.44, 0.07, 0, 3, "", "#7CFF5B", "transition"],
["Zoom In - center", "Transitions - Movement", "transition", "layer", 7, 69, 3, 65, 0, 1.32, 0.07, 0, 3, "", "#C0C8D8", "transition"],
["Zoom Out - center", "Transitions - Movement", "transition", "layer", 7, 69, 3, 65, 0, 1.08, 0.03, 0, 0, "", "#F5F0E6", "transition"],
["Card Wipe - left", "Transitions - Movement", "transition", "layer", -413, 9, 3, 100, 0, 1.92, 0.15, 0, 3, "ADBE Linear Wipe", "#C0C8D8", "transition"],
["Card Wipe - right", "Transitions - Movement", "transition", "layer", 427, 0, 3, 100, 0, 1.2, 0.11, 0, 1, "ADBE Linear Wipe", "#FF3B6B", "transition"],
["Slide - left", "Transitions - Movement", "transition", "layer", -427, 0, -3, 100, 0, 0.96, 0.11, 0, 2, "", "#8A5A2B", "transition"],
["Slide - right", "Transitions - Movement", "transition", "layer", 420, 9, 0, 100, 0, 0.6, 0.13, 0, 3, "", "#C0C8D8", "transition"],
["Slide - up", "Transitions - Movement", "transition", "layer", -387, 9, -3, 100, 0, 0.72, 0.05, 0, 2, "", "#FFD23B", "transition"],
["Slide - down", "Transitions - Movement", "transition", "layer", -373, 0, 3, 100, 0, 0.96, 0.09, 0, 3, "", "#4D7CFF", "transition"],
["Push - left", "Transitions - Movement", "transition", "layer", -427, 60, -3, 100, 0, 1.8, 0.03, 0, 0, "", "#B36BFF", "transition"],
["Push - right", "Transitions - Movement", "transition", "layer", 434, 51, 6, 100, 0, 1.08, 0.11, 0, 0, "", "#3BD1FF", "transition"],
["Spin Zoom", "Transitions - Movement", "transition", "layer", 0, 51, 180, 50, 0, 1.92, 0.03, 0, 1, "", "#101820", "transition"],
["Tumble In - transition", "Transitions - Movement", "transition", "layer", 7, 60, 273, 100, 0, 0.6, 0.11, 0, 2, "", "#8A5A2B", "transition"],
["Linear Wipe - left", "Transitions - Wipes", "transition", "line", -434, -9, -6, 100, 0, 2.04, 0.11, 0, 0, "ADBE Linear Wipe", "#3BD1FF", "transition"],
["Linear Wipe - right", "Transitions - Wipes", "transition", "line", 406, 0, -6, 100, 0, 1.44, 0.11, 0, 0, "ADBE Linear Wipe", "#B36BFF", "transition"],
["Linear Wipe - up", "Transitions - Wipes", "transition", "line", -380, 0, 0, 100, 0, 1.68, 0.05, 0, 1, "ADBE Linear Wipe", "#FF3B6B", "transition"],
["Linear Wipe - down", "Transitions - Wipes", "transition", "line", -387, -9, -3, 100, 0, 1.56, 0.03, 0, 0, "ADBE Linear Wipe", "#3BD1FF", "transition"],
["Radial Wipe - clockwise", "Transitions - Wipes", "transition", "layer", -380, 9, 0, 100, 0, 1.08, 0.13, 0, 2, "ADBE Linear Wipe", "#FFD23B", "transition"],
["Radial Wipe - counterclockwise", "Transitions - Wipes", "transition", "layer", -394, -9, -6, 100, 0, 1.68, 0.09, 0, 3, "ADBE Linear Wipe", "#7CFF5B", "transition"],
["Iris Wipe - circle", "Transitions - Wipes", "transition", "layer", 300, -180, 45, 100, 0, 1.2, 0.05, 0, 1, "ADBE Linear Wipe", "#FF3B6B", "transition"],
["Iris Wipe - diamond", "Transitions - Wipes", "transition", "layer", -394, 9, -6, 100, 0, 2.04, 0.13, 0, 3, "ADBE Linear Wipe", "#C0C8D8", "transition"],
["Band Wipe - horizontal", "Transitions - Wipes", "transition", "layer", -394, -9, -6, 100, 0, 0.6, 0.03, 0, 0, "ADBE Linear Wipe", "#3BD1FF", "transition"],
["Band Wipe - vertical", "Transitions - Wipes", "transition", "layer", -394, 9, -6, 100, 0, 1.56, 0.07, 0, 2, "ADBE Linear Wipe", "#FFD23B", "transition"],
["Venetian Blinds - horizontal", "Transitions - Wipes", "transition", "layer", 0, 51, 0, 100, 0, 2.04, 0.07, 0, 2, "ADBE Venetian Blinds", "#2EE6A8", "transition"],
["Venetian Blinds - vertical", "Transitions - Wipes", "transition", "layer", 14, 51, 6, 100, 0, 1.68, 0.07, 0, 0, "ADBE Venetian Blinds", "#3BD1FF", "transition"],
["Gradient Wipe - left", "Transitions - Wipes", "transition", "layer", -406, 0, 6, 100, 0, 1.08, 0.07, 0, 2, "ADBE Linear Wipe", "#8A5A2B", "transition"],
["Gradient Wipe - right", "Transitions - Wipes", "transition", "layer", 413, 9, -3, 100, 0, 1.44, 0.07, 0, 3, "ADBE Linear Wipe", "#C0C8D8", "transition"],
["Inky Iris Wipe", "Transitions - Wipes", "transition", "layer", -394, -9, -6, 100, 0, 1.56, 0.15, 0, 2, "ADBE Linear Wipe", "#2EE6A8", "transition"],
["Inky Linear Wipe", "Transitions - Wipes", "transition", "line", -366, 9, 6, 100, 0, 1.56, 0.13, 0, 0, "ADBE Linear Wipe", "#F5F0E6", "transition"],
["Clock Wipe", "Transitions - Wipes", "transition", "layer", -387, -9, -3, 100, 0, 0.6, 0.07, 0, 0, "ADBE Linear Wipe", "#3BD1FF", "transition"],
["Fan Wipe", "Transitions - Wipes", "transition", "layer", -373, -9, 3, 100, 0, 0.96, 0.09, 0, 3, "ADBE Linear Wipe", "#7CFF5B", "transition"],
["Fade In", "Transform", "behavior", "layer", 7, 60, 3, 100, 0, 1.56, 0.07, 0, 0, "", "#B36BFF", "behavior"],
["Fade Out", "Transform", "behavior", "layer", -14, 60, -6, 100, 0, 0.84, 0.15, 0, 0, "", "#B36BFF", "behavior"],
["Move In From Left", "Transform", "behavior", "layer", -406, 69, 6, 100, 100, 1.44, 0.11, 0, 1, "", "#FF8A3B", "behavior"],
["Move In From Right", "Transform", "behavior", "layer", 420, 60, 0, 100, 100, 1.56, 0.07, 0, 0, "", "#B36BFF", "behavior"],
["Move In From Top", "Transform", "behavior", "layer", -14, 69, -6, 100, 100, 1.56, 0.15, 0, 3, "", "#C0C8D8", "behavior"],
["Move In From Bottom", "Transform", "behavior", "layer", -14, -520, -6, 100, 100, 0.96, 0.15, 0, 0, "", "#B36BFF", "behavior"],
["Scale In", "Transform", "behavior", "layer", -7, 69, -3, 35, 100, 1.8, 0.15, 0, 3, "", "#C0C8D8", "behavior"],
["Scale Out", "Transform", "behavior", "layer", 0, 69, 0, 50, 100, 0.72, 0.09, 0, 3, "", "#C0C8D8", "behavior"],
["Rotate In", "Transform", "behavior", "layer", 14, 60, 276, 100, 100, 1.56, 0.13, 0, 2, "", "#8A5A2B", "behavior"],
["Rotate Out", "Transform", "behavior", "layer", -14, 69, 354, 100, 100, 1.08, 0.13, 0, 1, "", "#FF8A3B", "behavior"],
["Bounce In", "Transform", "behavior", "layer", 14, -320, 6, 100, 0, 0.96, 0.03, 0, 2, "", "#8A5A2B", "bounce"],
["Elastic Scale In", "Transform", "behavior", "layer", -7, 51, -3, 35, 100, 0.72, 0.07, 0, 3, "", "#7CFF5B", "behavior"],
["Whip Pan In", "Transform", "behavior", "layer", -7, 69, -3, 100, 100, 1.56, 0.13, 0, 1, "", "#FF8A3B", "behavior"],
["Whip Pan Out", "Transform", "behavior", "layer", 7, 60, 3, 100, 100, 0.96, 0.09, 0, 2, "", "#8A5A2B", "behavior"],
["Anticipate Pop", "Transform", "behavior", "layer", 0, 60, 0, 50, 100, 1.32, 0.13, 0, 3, "", "#4D7CFF", "behavior"],
["Recoil", "Transform", "behavior", "layer", 0, 60, 0, 100, 100, 0.84, 0.03, 0, 2, "", "#8A5A2B", "behavior"],
["Color Finesse - Bleach Bypass", "Synthetic Aperture", "image", "layer", 0, -9, 0, 100, 100, 1.32, 0.11, 0, 3, "ADBE Curves", "#7CFF5B", "image"],
["Color Finesse - Cross Process", "Synthetic Aperture", "image", "layer", -7, -9, -3, 100, 100, 1.32, 0.05, 0, 0, "ADBE Curves", "#3BD1FF", "image"],
["Color Finesse - Day for Night", "Synthetic Aperture", "image", "layer", 0, 9, 0, 100, 100, 1.2, 0.07, 0, 2, "ADBE Curves", "#FFD23B", "image"],
["Color Finesse - Sepia", "Synthetic Aperture", "image", "layer", -7, -9, -3, 100, 100, 0.6, 0.15, 0, 0, "ADBE Tint", "#3BD1FF", "image"],
["Color Finesse - Teal and Orange", "Synthetic Aperture", "image", "layer", 14, 0, 6, 100, 100, 0.72, 0.07, 0, 1, "ADBE Curves", "#FF3B6B", "image"],
["Color Finesse - Vibrance", "Synthetic Aperture", "image", "layer", -14, -9, -6, 100, 100, 1.2, 0.07, 0, 3, "ADBE Curves", "#7CFF5B", "image"]
];
var AP_FOLDERS = ["All Folders", "Backgrounds", "Behaviors", "Image - Creative", "Image - Special Effects", "Image - Utilities", "Shapes", "Sound Effects", "Synthetics", "Text - 3D Text", "Text - Animate In", "Text - Animate Out", "Text - Blurs", "Text - Curves and Spins", "Text - Expressions", "Text - Fill and Stroke", "Text - Graphical", "Text - Lights and Optical", "Text - Mechanical", "Text - Miscellaneous", "Text - Multi-Line", "Text - Organic", "Text - Paths", "Text - Rotation", "Text - Scale", "Text - Tracking", "Transitions - Dissolves", "Transitions - Movement", "Transitions - Wipes", "Transform", "Synthetic Aperture"];
var AP_KINDS = ["All Kinds","text-in","text-out","behavior","background","image","transition","shape","sound","synthetic"];
var AP_FILTERED = [];
var AP_CURRENT = -1;

function apStatus(msg) { try { ui.setText("status", msg); } catch (e) {} }
function apFail(err) {
    var msg = (err && err.message) ? err.message : String(err);
    apStatus("Error: " + msg);
    try { ui.alert("AE Animation Presets: " + msg); } catch (e) {}
    return false;
}
function apGuard(label, fn) {
    try {
        try { app.beginUndoGroup("AE Animation Presets " + label); } catch (e0) {}
        var r = fn();
        try { app.endUndoGroup(); } catch (e1) {}
        return r;
    } catch (e) {
        try { app.endUndoGroup(); } catch (e2) {}
        return apFail(e);
    }
}
function apComp() {
    var c = app.project && app.project.activeItem;
    if (!c) throw new Error("Open a composition first.");
    return c;
}
function apNum(id, d) { var v = Number(ui.get(id)); return isFinite(v) ? v : d; }
function apBool(id) { try { return !!ui.get(id); } catch (e) { return false; } }
function apRand(seed) {
    var s = (Math.abs(Math.round(seed)) % 2147483646) + 1;
    return function () { s = (s * 48271) % 2147483647; return s / 2147483647; };
}
function apPreset(i) {
    var e = AP_CATALOG[i];
    return {index:i, name:e[0], folder:e[1], kind:e[2], unit:e[3], dx:e[4], dy:e[5], rot:e[6],
            scale:e[7], opacity:e[8], dur:e[9], stagger:e[10], random:e[11], ease:e[12],
            fx:e[13], color:e[14], style:e[15]};
}
function apFavs() { try { return storage.get("ap.favs", []) || []; } catch (e) { return []; } }
function apIsFav(name) { return apFavs().indexOf(name) >= 0; }

function apRefresh() {
    var q = "";
    try { q = String(ui.get("apSearch") || "").toLowerCase(); } catch (e) { q = ""; }
    var fi = Math.round(apNum("apFolder", 0));
    var ki = Math.round(apNum("apKind", 0));
    var favOnly = apBool("apFavOnly");
    AP_FILTERED = [];
    for (var i = 0; i < AP_CATALOG.length; i++) {
        var p = apPreset(i);
        if (fi > 0 && p.folder !== AP_FOLDERS[fi]) continue;
        if (ki > 0 && p.kind !== AP_KINDS[ki]) continue;
        if (favOnly && !apIsFav(p.name)) continue;
        if (q && (p.name + " " + p.folder + " " + p.kind).toLowerCase().indexOf(q) < 0) continue;
        AP_FILTERED.push(i);
    }
    var items = AP_FILTERED.map(function (idx) {
        var p = apPreset(idx);
        return {id:String(idx), label:(apIsFav(p.name) ? "* " : "") + p.name,
                detail:p.folder + " - " + p.kind + " - " + p.style};
    });
    if (!items.length) items = [{id:"none", label:"No presets match", detail:"Clear the search or folder filter"}];
    try { ui.setItems("apList", items); } catch (e) {}
    apStatus(AP_FILTERED.length + " of " + AP_CATALOG.length + " presets shown.");
    return AP_FILTERED.length;
}
function apInit() {
    apRefresh();
    var recent = [];
    try { recent = storage.get("ap.recent", []) || []; } catch (e) {}
    try { ui.setText("apRecent", "Recent: " + (recent.length ? recent.join(", ") : "-")); } catch (e) {}
    var cur = -1;
    try { cur = Number(storage.get("ap.cur", -1)); } catch (e) {}
    if (cur >= 0 && cur < AP_CATALOG.length) apShow(cur);
}
function apShow(i) {
    AP_CURRENT = i;
    var p = apPreset(i);
    try { storage.set("ap.cur", i); } catch (e) {}
    try { ui.setText("apCurrent", "Preset: " + p.name); } catch (e) {}
    try { ui.setText("apInfo", p.folder + " | " + p.kind + " | unit " + p.unit + " | " + p.dur + "s | style " + p.style +
        (p.fx ? " | effect " + p.fx : "") + " | color " + p.color); } catch (e) {}
}
function apPick(id) {
    if (!id || id === "none") return;
    apShow(Number(id));
}
function apClearSearch() { try { ui.set("apSearch", ""); } catch (e) {} apRefresh(); }
function apRandom() {
    if (!AP_FILTERED.length) apRefresh();
    if (!AP_FILTERED.length) return;
    var r = apRand(apNum("apSeed", 7) + AP_FILTERED.length * 31 + Math.floor(Math.random() * 100000));
    apShow(AP_FILTERED[Math.floor(r() * AP_FILTERED.length)]);
    apStatus("Random preset: " + apPreset(AP_CURRENT).name);
}
function apFav() {
    if (AP_CURRENT < 0) { apStatus("Select a preset first."); return; }
    var p = apPreset(AP_CURRENT), favs = apFavs(), i = favs.indexOf(p.name);
    if (i >= 0) favs.splice(i, 1); else favs.push(p.name);
    try { storage.set("ap.favs", favs); } catch (e) {}
    apRefresh(); apShow(AP_CURRENT);
    apStatus((i >= 0 ? "Removed favorite: " : "Favorite: ") + p.name);
}
function apDetails() {
    if (AP_CURRENT < 0) { apStatus("Select a preset first."); return; }
    var p = apPreset(AP_CURRENT);
    var txt = p.name + (String.fromCharCode(10) + "Folder: ") + p.folder + (String.fromCharCode(10) + "Kind: ") + p.kind + (String.fromCharCode(10) + "Unit: ") + p.unit +
        (String.fromCharCode(10) + "Offset: ") + p.dx + ", " + p.dy + "  Rotation: " + p.rot + "  Scale: " + p.scale + "%  Opacity: " + p.opacity +
        (String.fromCharCode(10) + "Duration: ") + p.dur + "s  Stagger: " + p.stagger + "s  Random: " + (p.random ? "yes" : "no") +
        (String.fromCharCode(10) + "Style: ") + p.style + (p.fx ? (String.fromCharCode(10) + "Effect tried: ") + p.fx : "") + (String.fromCharCode(10) + "Color: ") + p.color;
    try { ui.alert(txt); } catch (e) { apStatus(txt); }
}
function apCopyCatalog() {
    var lines = AP_CATALOG.map(function (e) { return e[1] + " / " + e[0] + " (" + e[2] + ")"; });
    try { clipboard.writeText(lines.join(String.fromCharCode(10))); apStatus("Catalog copied (" + lines.length + " presets)."); }
    catch (e) { apFail(e); }
}
var AP_SETTING_IDS = ["apFolder","apKind","apStart","apDurScale","apStagger","apEase","apSeed","apReverse","apRandomOrder",
    "apLoop","apMarkers","apAmount","apDistance","apRotScale","apScaleAmt","apFade","apMove","apSpin","apZoom","apExpr",
    "apClearKeys","apSplit","apSplitUnit","apHideOrig","apCharSpace","apLineSpace","apUseFx","apFxAmt","apUseTint",
    "apGenCount","apGenOpacity","apGenDur","apFavOnly"];
function apSaveSettings() {
    var s = {};
    for (var i = 0; i < AP_SETTING_IDS.length; i++) { try { s[AP_SETTING_IDS[i]] = ui.get(AP_SETTING_IDS[i]); } catch (e) {} }
    try { storage.set("ap.settings", s); apStatus("Settings saved."); } catch (e) { apFail(e); }
}
function apLoadSettings() {
    var s = null;
    try { s = storage.get("ap.settings", null); } catch (e) {}
    if (!s) { apStatus("No saved settings yet."); return; }
    var n = 0;
    for (var i = 0; i < AP_SETTING_IDS.length; i++) {
        if (s[AP_SETTING_IDS[i]] !== undefined) { try { ui.set(AP_SETTING_IDS[i], s[AP_SETTING_IDS[i]]); n++; } catch (e) {} }
    }
    apRefresh(); apStatus("Settings loaded (" + n + " controls).");
}
function apReset() {
    try { ui.set("apSearch", ""); ui.set("apFolder", 0); ui.set("apKind", 0); ui.set("apDurScale", 100);
          ui.set("apAmount", 100); ui.set("apSplit", true); ui.set("apFavOnly", false); } catch (e) {}
    apRefresh(); apStatus("Panel reset.");
}
function apSample() {
    return apGuard("Sample Text", function () {
        var c = apComp();
        var txt = "Animation Presets";
        try { txt = String(ui.get("apSampleText") || txt); } catch (e) {}
        var l = c.layers.addText(txt);
        l.name = "Preset Sample";
        try { l.position.setValue([c.width / 2, c.height / 2]); } catch (e) {}
        apStatus("Sample text layer created. Select it and Apply a Text preset.");
    });
}

// ---------- property helpers ----------
function apProp(layer, name) { try { return layer[name] || null; } catch (e) { return null; } }
function apVal(layer, name, fallback) {
    var p = apProp(layer, name);
    if (p && p.value !== undefined) return p.value;
    return fallback;
}
function apClearKeys(p) {
    try { while (p && p.numKeys && p.numKeys > 0) p.removeKey(p.numKeys); } catch (e) {}
}
function apKey(p, t, v) {
    if (!p) return false;
    try { if (p.setValueAtTime) { p.setValueAtTime(t, v); return true; } } catch (e) {}
    try { p.setValue(v); return true; } catch (e) { return false; }
}
function apEaseKeys(p, easeMode) {
    if (!p || !p.numKeys) return;
    for (var k = 1; k <= p.numKeys; k++) {
        try { if (p.setInterpolationTypeAtKey) p.setInterpolationTypeAtKey(k, easeMode === 1 ? "linear" : "bezier"); } catch (e) {}
    }
}
function apExpr(p, code) {
    if (!p) return false;
    try {
        p.expression = code;
        try { p.expressionEnabled = true; } catch (e) {}
        var err = "";
        try { err = String(p.expressionError || ""); } catch (e) { err = ""; }
        if (err) { try { p.expression = ""; } catch (e) {} return false; }
        return true;
    } catch (e) { return false; }
}
function apHexRgb(hex) {
    var h = String(hex || "#ffffff");
    if (h.charAt(0) === "#") h = h.slice(1);
    return [parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255];
}
function apTryEffect(layer, p, opts) {
    if (!opts.useFx || !p.fx) return "";
    var fx = null;
    try { if (layer.effects && layer.effects.addProperty) fx = layer.effects.addProperty(p.fx); } catch (e) { fx = null; }
    if (!fx) { try { if (layer.addEffect) fx = layer.addEffect(p.fx); } catch (e) { fx = null; } }
    if (!fx) { try { if (layer.addEffect) fx = layer.addEffect(p.name); } catch (e) { fx = null; } }
    if (!fx) return " (effect " + p.fx + " unavailable in this API; keyframes applied)";
    // nudge common numeric parameters when present
    var names = ["Amount","Radius","Blurriness","Opacity","Threshold","Intensity","Completion","Transition Completion","Value","Scale","Width","Height"];
    for (var i = 0; i < names.length; i++) {
        try {
            var pr = fx.property ? fx.property(names[i]) : null;
            if (pr && typeof pr.value === "number") pr.setValue(pr.value * opts.fxAmt);
        } catch (e) {}
    }
    return " (effect " + p.fx + " added)";
}
function apOpts() {
    return {
        startMode: Math.round(apNum("apStart", 0)),
        durScale: apNum("apDurScale", 100) / 100,
        extraStagger: apNum("apStagger", 0),
        ease: Math.round(apNum("apEase", 0)),
        seed: apNum("apSeed", 7),
        reverse: apBool("apReverse"), randomOrder: apBool("apRandomOrder"),
        loop: apBool("apLoop"), markers: apBool("apMarkers"),
        amount: apNum("apAmount", 100) / 100, distance: apNum("apDistance", 100) / 100,
        rotScale: apNum("apRotScale", 100) / 100, scaleAmt: apNum("apScaleAmt", 100) / 100,
        fade: apBool("apFade"), move: apBool("apMove"), spin: apBool("apSpin"), zoom: apBool("apZoom"),
        useExpr: apBool("apExpr"), clearKeys: apBool("apClearKeys"),
        split: apBool("apSplit"), splitUnit: Math.round(apNum("apSplitUnit", 0)),
        hideOrig: apBool("apHideOrig"), charSpace: apNum("apCharSpace", 100) / 100,
        lineSpace: apNum("apLineSpace", 120) / 100,
        useFx: apBool("apUseFx"), fxAmt: apNum("apFxAmt", 100) / 100,
        useTint: apBool("apUseTint"), tint: null,
        genCount: Math.max(1, Math.round(apNum("apGenCount", 14))),
        genOpacity: apNum("apGenOpacity", 85), genDur: apNum("apGenDur", 5)
    };
}
function apStartTime(c, layer, opts) {
    if (opts.startMode === 1 && layer) return Number(layer.inPoint || 0);
    if (opts.startMode === 2) return 0;
    return Number(c.time || 0);
}
function apOrder(n, opts, rnd) {
    var idx = [], i;
    for (i = 0; i < n; i++) idx.push(i);
    if (opts.reverse) idx.reverse();
    if (opts.randomOrder) {
        for (i = n - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)); var t = idx[i]; idx[i] = idx[j]; idx[j] = t; }
    }
    var pos = [];
    for (i = 0; i < n; i++) pos[idx[i]] = i;
    return pos;
}

// ---------- core animator: one layer, one unit ----------
function apAnimateLayer(layer, p, t0, opts, unitIndex, unitCount, forceOut) {
    var rnd = apRand(opts.seed * 7919 + unitIndex * 131 + p.index);
    var dur = Math.max(0.05, p.dur * opts.durScale);
    var isOut = forceOut || p.kind === "text-out" || p.style === "out";
    var dx = p.dx * opts.distance * opts.amount, dy = p.dy * opts.distance * opts.amount;
    var rot = p.rot * opts.rotScale * opts.amount;
    if (p.random) { dx += (rnd() * 2 - 1) * 160 * opts.amount; dy += (rnd() * 2 - 1) * 110 * opts.amount; rot += (rnd() * 2 - 1) * 40; }
    var pos0 = apVal(layer, "position", [0, 0]);
    var scl0 = apVal(layer, "scale", [100, 100]);
    var rot0 = apVal(layer, "rotation", 0); if (Array.isArray(rot0)) rot0 = rot0[rot0.length - 1];
    var opa0 = apVal(layer, "opacity", 100);
    var baseScale = (Array.isArray(scl0) ? scl0[0] : scl0) || 100;
    var startScale = baseScale * (1 + (p.scale / 100 - 1) * opts.scaleAmt * opts.amount);
    if (p.style === "stretch") startScale = baseScale * 0.45;
    var startOpa = opts.fade ? Math.min(opa0, p.opacity + (100 - p.opacity) * (1 - opts.amount)) : opa0;
    if (p.style === "typewriter") startOpa = 0;
    var posP = apProp(layer, "position"), sclP = apProp(layer, "scale"),
        rotP = apProp(layer, "rotation"), opaP = apProp(layer, "opacity");
    if (opts.clearKeys) { apClearKeys(posP); apClearKeys(sclP); apClearKeys(rotP); apClearKeys(opaP); }
    var easeMode = opts.ease === 0 ? p.ease : opts.ease - 1;
    var steps = 1;
    if (p.style === "path") steps = 6;
    else if (p.style === "bounce" || easeMode === 4) steps = 5;
    else if (p.style === "flicker") steps = 8;
    else if (easeMode === 3) steps = 3;
    function frac(u) { // eased progress 0..1
        if (easeMode === 0) return u;
        if (easeMode === 1) return u * u;
        if (easeMode === 2) return 1 - (1 - u) * (1 - u);
        if (easeMode === 3) return u * u * (3 - 2 * u);
        if (easeMode === 4) return 1 + 2.2 * Math.pow(u - 1, 3) + 1.2 * Math.pow(u - 1, 2); // overshoot
        return u;
    }
    for (var s = 0; s <= steps; s++) {
        var u = s / steps;
        var f = isOut ? 1 - frac(u) : frac(u);
        var t = t0 + u * dur;
        var bounce = (p.style === "bounce") ? Math.abs(Math.sin(u * Math.PI * 2.5)) * (1 - u) * 90 : 0;
        var flick = (p.style === "flicker") ? ((s % 2 === 0) ? 0.15 : 1) : 1;
        if (opts.move && posP) {
            var px = pos0[0] + dx * (1 - f), py = pos0[1] + dy * (1 - f) - bounce;
            if (p.style === "path") {
                var ang = (1 - f) * Math.PI * 1.5 + unitIndex * 0.35;
                px = pos0[0] + Math.cos(ang) * Math.abs(dx) * (1 - f);
                py = pos0[1] + Math.sin(ang) * Math.abs(dy || 140) * (1 - f);
            }
            if (p.style === "tracking") px = pos0[0] + dx * (1 - f) * (unitIndex - (unitCount - 1) / 2);
            apKey(posP, t, [px, py]);
        }
        if (opts.zoom && sclP) {
            var sc = startScale + (baseScale - startScale) * f;
            var sx = sc, sy = sc;
            if (p.style === "stretch") { sx = baseScale * (0.4 + 0.6 * f); sy = baseScale * (1.6 - 0.6 * f); }
            apKey(sclP, t, [sx, sy]);
        }
        if (opts.spin && rotP && rot !== 0) apKey(rotP, t, rot0 + rot * (1 - f));
        if (opts.fade && opaP) apKey(opaP, t, Math.max(0, Math.min(100, (startOpa + (opa0 - startOpa) * f) * flick)));
    }
    apEaseKeys(posP, easeMode); apEaseKeys(sclP, easeMode); apEaseKeys(rotP, easeMode); apEaseKeys(opaP, easeMode);
    if (opts.loop && opaP) apKey(opaP, t0 + dur * 2, isOut ? opa0 : startOpa);
    return dur;
}

// ---------- text handling ----------
function apDoc(layer, t) {
    try {
        var st = layer.sourceText;
        var d = (st && st.valueAtTime) ? st.valueAtTime(t) : (st ? st.value : null);
        if (d) return JSON.parse(JSON.stringify(d));
    } catch (e) {}
    return {text: String(layer.text || layer.name || "")};
}
function apIsText(layer) {
    try { if (layer.type === "text") return true; } catch (e) {}
    try { return !!layer.sourceText; } catch (e) { return false; }
}
function apUnits(text, unit) {
    var out = [], i, parts;
    if (unit === "word") {
        parts = String(text).split(" ");
        for (i = 0; i < parts.length; i++) if (parts[i].length) out.push(parts[i]);
    } else if (unit === "line") {
        parts = String(text).split(String.fromCharCode(10));
        for (i = 0; i < parts.length; i++) if (parts[i].length) out.push(parts[i]);
    } else {
        var s = String(text);
        for (i = 0; i < s.length; i++) if (s.charAt(i) !== String.fromCharCode(10)) out.push(s.charAt(i));
    }
    return out;
}
function apTextSpecial(c, layer, p, t0, opts) {
    // scramble / typewriter / buzz / counters via sourceText hold keyframes
    var doc = apDoc(layer, t0), full = String(doc.text || "");
    if (!full || !layer.sourceText) return false;
    var dur = Math.max(0.2, p.dur * opts.durScale);
    var chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    try { chars = String(ui.get("apScrambleChars") || chars); } catch (e) {}
    var rnd = apRand(opts.seed * 104729 + p.index);
    var steps = Math.max(4, Math.min(60, Math.round(dur * (c.frameRate || 30) / 2)));
    if (opts.clearKeys) apClearKeys(layer.sourceText);
    for (var s = 0; s <= steps; s++) {
        var u = s / steps, out = "", i;
        if (p.style === "typewriter") {
            out = full.slice(0, Math.round(full.length * u));
            if (!out) out = " ";
        } else if (p.style === "scramble") {
            var reveal = Math.floor(full.length * u);
            for (i = 0; i < full.length; i++) {
                if (full.charAt(i) === " " || i < reveal) out += full.charAt(i);
                else out += chars.charAt(Math.floor(rnd() * chars.length));
            }
            if (p.kind === "text-out" || p.name.indexOf("Encoder") >= 0) out = out.slice(0, Math.max(1, Math.round(full.length * (1 - u))));
        } else if (p.style === "buzz") {
            var words = ["Synergy","Paradigm","Leverage","Robust","Scalable","Holistic","Dynamic","Seamless","Cutting Edge","Best Practice"];
            out = words[Math.floor(rnd() * words.length)];
            if (u > 0.85) out = full;
        } else if (p.style === "framenum") {
            out = String(Math.round((t0 + u * dur) * (c.frameRate || 30)));
        } else if (p.style === "timecode") {
            var tt = t0 + u * dur, fps = c.frameRate || 30;
            var fr = Math.floor((tt - Math.floor(tt)) * fps), ss = Math.floor(tt) % 60, mm = Math.floor(tt / 60) % 60, hh = Math.floor(tt / 3600);
            out = (hh < 10 ? "0" : "") + hh + ":" + (mm < 10 ? "0" : "") + mm + ":" + (ss < 10 ? "0" : "") + ss + ":" + (fr < 10 ? "0" : "") + fr;
        } else if (p.style === "randnum") {
            out = String(Math.floor(rnd() * 100));
        } else return false;
        var d = JSON.parse(JSON.stringify(doc)); d.text = out;
        try { layer.sourceText.setValueAtTime(t0 + u * dur, d); } catch (e) { return false; }
    }
    for (var k = 1; k <= (layer.sourceText.numKeys || 0); k++) {
        try { layer.sourceText.setInterpolationTypeAtKey(k, "hold"); } catch (e) {}
    }
    // gentle fade/slide on top
    apAnimateLayer(layer, p, t0, opts, 0, 1, false);
    return true;
}
function apSplitText(c, layer, p, t0, opts, forceOut) {
    var doc = apDoc(layer, t0), full = String(doc.text || "");
    var unit = p.unit;
    if (opts.splitUnit === 1) unit = "char"; else if (opts.splitUnit === 2) unit = "word"; else if (opts.splitUnit === 3) unit = "line";
    var units = apUnits(full, unit);
    if (units.length < 2 || units.length > 120) return 0;
    var pos0 = apVal(layer, "position", [c.width / 2, c.height / 2]);
    var fontSize = Number(doc.fontSize || doc.size || 48) || 48;
    var unitW = fontSize * (unit === "char" ? 0.62 : unit === "word" ? 2.6 : 0) * opts.charSpace;
    var totalW = unitW * units.length;
    var rnd = apRand(opts.seed * 31 + p.index);
    var order = apOrder(units.length, opts, rnd);
    var made = 0;
    for (var i = 0; i < units.length; i++) {
        var nl = null;
        try { nl = c.layers.addText(units[i] === " " ? " " : units[i]); } catch (e) { nl = null; }
        if (!nl) continue;
        nl.name = p.name + " " + (i + 1);
        try {
            var d = JSON.parse(JSON.stringify(doc)); d.text = units[i];
            if (nl.sourceText) nl.sourceText.setValue(d);
        } catch (e) {}
        var x = pos0[0], y = pos0[1];
        if (unit === "line") y = pos0[1] + (i - (units.length - 1) / 2) * fontSize * opts.lineSpace;
        else x = pos0[0] - totalW / 2 + unitW * (i + 0.5);
        try { nl.position.setValue([x, y]); } catch (e) {}
        try { nl.inPoint = layer.inPoint; nl.outPoint = layer.outPoint; } catch (e) {}
        var stag = (p.stagger + opts.extraStagger) * order[i];
        if (p.random) stag += rnd() * 0.25;
        apAnimateLayer(nl, p, t0 + stag, opts, i, units.length, forceOut);
        apTryEffect(nl, p, opts);
        made++;
    }
    if (made && opts.hideOrig) { try { layer.enabled = false; } catch (e) { try { layer.opacity.setValue(0); } catch (e2) {} } }
    return made;
}

// ---------- behaviors / expressions ----------
function apBehavior(c, layer, p, t0, opts) {
    var n = p.name.toLowerCase(), amt = opts.amount, note = "";
    var posP = apProp(layer, "position"), rotP = apProp(layer, "rotation"),
        sclP = apProp(layer, "scale"), opaP = apProp(layer, "opacity");
    if (opts.useExpr) {
        if (n.indexOf("wiggle - position") >= 0) note = apExpr(posP, "wiggle(" + (2 * amt) + ", " + (30 * amt) + ")") ? "expression" : "";
        else if (n.indexOf("wiggle - rotation") >= 0) note = apExpr(rotP, "wiggle(" + (2 * amt) + ", " + (15 * amt) + ")") ? "expression" : "";
        else if (n.indexOf("wiggle - scale") >= 0 || n.indexOf("gelatin") >= 0) note = apExpr(sclP, "s = wiggle(" + (3 * amt) + ", " + (12 * amt) + "); [s[0], 200 - s[1]]") ? "expression" : "";
        else if (n.indexOf("wiggle - shear") >= 0) note = apExpr(rotP, "wiggle(" + (4 * amt) + ", " + (8 * amt) + ")") ? "expression (shear approximated by rotation)" : "";
        else if (n.indexOf("wigglerama") >= 0) {
            var a = apExpr(posP, "wiggle(2, " + (40 * amt) + ")");
            var b = apExpr(rotP, "wiggle(3, " + (20 * amt) + ")");
            var d = apExpr(sclP, "wiggle(2, " + (15 * amt) + ")");
            note = (a || b || d) ? "expressions" : "";
        }
        else if (n.indexOf("autoscroll - horizontal") >= 0) note = apExpr(posP, "[value[0] + (time - " + t0 + ") * " + (120 * amt) + ", value[1]]") ? "expression" : "";
        else if (n.indexOf("autoscroll - vertical") >= 0) note = apExpr(posP, "[value[0], value[1] + (time - " + t0 + ") * " + (120 * amt) + "]") ? "expression" : "";
        else if (n.indexOf("drift") >= 0) note = apExpr(posP, "[value[0] + Math.sin(time * 0.5) * " + (60 * amt) + ", value[1] + Math.cos(time * 0.37) * " + (40 * amt) + "]") ? "expression" : "";
        else if (n.indexOf("rotate over") >= 0) note = apExpr(rotP, "value + (time - " + t0 + ") * " + (45 * amt)) ? "expression" : "";
        else if (n.indexOf("random on-off") >= 0) note = apExpr(opaP, "seedRandom(Math.floor(time * 8), true); random() > 0.5 ? 100 : 0") ? "expression" : "";
        else if (n.indexOf("wave value") >= 0) note = apExpr(opaP, "50 + 50 * Math.sin(time * " + (3 * amt) + ")") ? "expression" : "";
        else if (n.indexOf("random colors") >= 0) note = apExpr(opaP, "70 + 30 * Math.sin(time * 2)") ? "expression (color approximated by opacity pulse)" : "";
    }
    if (note) return note;
    // keyframed fallback / fade & bounce & flash behaviors
    var dur = Math.max(0.1, p.dur * opts.durScale);
    if (n.indexOf("fade in+out") >= 0) {
        var span = Math.max(dur * 2, (Number(layer.outPoint || c.duration) - Number(layer.inPoint || 0)));
        apKey(opaP, t0, 0); apKey(opaP, t0 + dur, 100);
        apKey(opaP, Math.max(t0 + dur, t0 + span - dur), 100); apKey(opaP, t0 + span, 0);
        return "keyframes";
    }
    if (n.indexOf("fade in") >= 0) { apKey(opaP, t0, 0); apKey(opaP, t0 + dur, 100); return "keyframes"; }
    if (n.indexOf("fade out") >= 0) { apKey(opaP, t0, 100); apKey(opaP, t0 + dur, 0); return "keyframes"; }
    if (n.indexOf("flash") >= 0) {
        var rnd = apRand(opts.seed + p.index);
        for (var i = 0; i <= 10; i++) apKey(opaP, t0 + i * dur / 5, (n.indexOf("random") >= 0 ? (rnd() > 0.5 ? 100 : 10) : (i % 2 ? 100 : 10)));
        return "keyframes";
    }
    if (n.indexOf("bounce") >= 0) { apAnimateLayer(layer, p, t0, opts, 0, 1, false); return "keyframes"; }
    apAnimateLayer(layer, p, t0, opts, 0, 1, false);
    return "keyframes";
}

// ---------- generation: backgrounds / synthetics / shapes ----------
function apGenerate(c, p, t0, opts) {
    var color = opts.useTint && opts.tint ? opts.tint : p.color;
    var rgb = apHexRgb(color);
    var dur = opts.genDur;
    var base = null;
    try { base = c.layers.addSolid(rgb, p.name + " BG", c.width, c.height); } catch (e) { base = null; }
    if (!base) throw new Error("Could not create a solid layer for " + p.name + ".");
    try { base.position.setValue([c.width / 2, c.height / 2]); } catch (e) {}
    try { base.inPoint = t0; base.outPoint = Math.min(c.duration, t0 + dur); } catch (e) {}
    try { base.opacity.setValue(p.kind === "shape" ? 35 : 92); } catch (e) {}
    var fxNote = apTryEffect(base, p, opts);
    // animated accent shapes / solids
    var rnd = apRand(opts.seed * 17 + p.index);
    var count = opts.genCount;
    var shapeTypes = ["ellipse", "roundedSquare", "star", "rectangle", "triangle"];
    var made = 1;
    for (var i = 0; i < count; i++) {
        var l = null;
        var isShape = (i % 2 === 0);
        if (isShape) {
            try { l = c.layers.addShape(shapeTypes[(p.index + i) % shapeTypes.length]); } catch (e) { l = null; }
        }
        if (!l) {
            var sz = 40 + rnd() * 220;
            try { l = c.layers.addSolid(apHexRgb(["#ffffff", color, "#101820", "#ffd23b"][(i + p.index) % 4]),
                    p.name + " " + (i + 1), Math.round(sz), Math.round(sz * (0.4 + rnd()))); } catch (e) { l = null; }
        }
        if (!l) continue;
        l.name = p.name + " " + (i + 1);
        var x = rnd() * c.width, y = rnd() * c.height;
        try { l.position.setValue([x, y]); } catch (e) {}
        try { l.inPoint = t0; l.outPoint = Math.min(c.duration, t0 + dur); } catch (e) {}
        try { l.opacity.setValue(opts.genOpacity * (0.35 + rnd() * 0.65)); } catch (e) {}
        var drift = (p.name.toLowerCase().indexOf("rising") >= 0 || p.name.toLowerCase().indexOf("smoke") >= 0) ? -260 :
                    (p.name.toLowerCase().indexOf("racing") >= 0 || p.name.toLowerCase().indexOf("speed") >= 0 || p.name.toLowerCase().indexOf("streak") >= 0) ? 0 : (rnd() * 2 - 1) * 160;
        var driftX = (p.name.toLowerCase().indexOf("racing") >= 0 || p.name.toLowerCase().indexOf("speed") >= 0 || p.name.toLowerCase().indexOf("streak") >= 0 || p.name.toLowerCase().indexOf("river") >= 0) ? 520 : (rnd() * 2 - 1) * 220;
        apKey(apProp(l, "position"), t0, [x, y]);
        apKey(apProp(l, "position"), t0 + dur, [x + driftX, y + drift]);
        apKey(apProp(l, "rotation"), t0, rnd() * 90 - 45);
        apKey(apProp(l, "rotation"), t0 + dur, rnd() * 360 - 180);
        var sc = 40 + rnd() * 140;
        apKey(apProp(l, "scale"), t0, [sc, sc]);
        apKey(apProp(l, "scale"), t0 + dur, [sc * (0.6 + rnd()), sc * (0.6 + rnd())]);
        if (opts.useExpr) apExpr(apProp(l, "opacity"), "value * (0.75 + 0.25 * Math.sin(time * " + (1 + rnd() * 3).toFixed(2) + " + " + (rnd() * 6).toFixed(2) + "))");
        made++;
    }
    return made + " layers created" + fxNote;
}

// ---------- sound (honest approximation) ----------
function apSound(c, p, t0, opts) {
    var patterns = {
        "Blaster":[0,0.12,0.24,0.5], "Busy":[0,0.25,0.5,0.75,1.0,1.25],
        "CallAdobe":[0,0.3,0.6,0.9,1.4], "DialTone-US":[0,1.5],
        "DTMF":[0,0.18,0.36,0.54,0.72,0.9,1.08], "PhoneCompany":[0,0.4,0.8,1.6],
        "RingingPhone-US":[0,0.2,0.4,1.2,1.4,1.6,2.4]
    };
    var pat = patterns[p.name] || [0, 0.3, 0.6];
    var nul = null;
    try { nul = c.layers.addNull(false); } catch (e) { nul = null; }
    if (nul) {
        nul.name = p.name + " (sound cue - no audio synthesized)";
        try { nul.position.setValue([c.width / 2, c.height / 2]); } catch (e) {}
        for (var i = 0; i < pat.length; i++) {
            apKey(apProp(nul, "opacity"), t0 + pat[i], 100);
            apKey(apProp(nul, "opacity"), t0 + pat[i] + 0.08, 20);
            apKey(apProp(nul, "scale"), t0 + pat[i], [130, 130]);
            apKey(apProp(nul, "scale"), t0 + pat[i] + 0.12, [100, 100]);
        }
    }
    var sel = c.selectedLayers || [];
    var levelNote = "";
    for (var j = 0; j < sel.length; j++) {
        var lvl = apProp(sel[j], "audioLevels") || apProp(sel[j], "audioLevel");
        if (lvl) {
            for (var k = 0; k < pat.length; k++) {
                apKey(lvl, t0 + pat[k], [0, 0]);
                apKey(lvl, t0 + pat[k] + 0.1, [-24, -24]);
            }
            levelNote = " Audio level keyframes added to selected layer.";
        }
    }
    if (opts.markers && c.addMarker) {
        for (var m = 0; m < pat.length; m++) { try { c.addMarker(t0 + pat[m], p.name, p.color); } catch (e) {} }
    }
    return "cue markers/null created (original sound is not synthesized)." + levelNote;
}

// ---------- image / transition ----------
function apImage(c, layer, p, t0, opts) {
    var note = apTryEffect(layer, p, opts);
    var n = p.name.toLowerCase(), dur = Math.max(0.2, p.dur * opts.durScale);
    var pos0 = apVal(layer, "position", [c.width / 2, c.height / 2]);
    if (n.indexOf("inset") >= 0 || n.indexOf("lower third") >= 0 || n.indexOf("left third") >= 0) {
        apKey(apProp(layer, "scale"), t0, [100, 100]);
        apKey(apProp(layer, "scale"), t0 + dur, [42, 42]);
        apKey(apProp(layer, "position"), t0, pos0);
        apKey(apProp(layer, "position"), t0 + dur, [c.width * (n.indexOf("left") >= 0 ? 0.22 : 0.72), c.height * 0.74]);
    } else if (n.indexOf("flip + flop") >= 0) {
        apKey(apProp(layer, "scale"), t0, [-100, -100]);
    } else if (n.indexOf("flip") >= 0) {
        apKey(apProp(layer, "scale"), t0, [100, -100]);
    } else if (n.indexOf("flop") >= 0) {
        apKey(apProp(layer, "scale"), t0, [-100, 100]);
    } else if (n.indexOf("mood") >= 0 || n.indexOf("vignette") >= 0 || n.indexOf("light leak") >= 0) {
        apKey(apProp(layer, "opacity"), t0, 55);
        apKey(apProp(layer, "opacity"), t0 + dur, 100);
        if (opts.useExpr) apExpr(apProp(layer, "opacity"), "85 + 15 * Math.sin(time * 0.8)");
    } else if (n.indexOf("bad tv") >= 0 || n.indexOf("motion registration") >= 0) {
        if (opts.useExpr) apExpr(apProp(layer, "position"), "[value[0] + wiggle(18, 6)[0] - value[0], value[1] + Math.sin(time * 40) * 3]");
        apKey(apProp(layer, "opacity"), t0, 80); apKey(apProp(layer, "opacity"), t0 + dur, 100);
    } else {
        // colorize / bloom / contrast / grayscale etc: effect-first, gentle settle keyframes as fallback signal
        apKey(apProp(layer, "opacity"), t0, 92);
        apKey(apProp(layer, "opacity"), t0 + dur, 100);
    }
    return note || " (no effect API; transform/opacity approximation applied)";
}
function apTransition(c, layer, p, t0, opts, forceOut) {
    var note = apTryEffect(layer, p, opts);
    var pp = {index:p.index, name:p.name, folder:p.folder, kind:"text-out", unit:"layer",
              dx:p.dx || -500, dy:p.dy || 0, rot:p.rot, scale:p.scale === 100 ? 70 : p.scale,
              opacity:0, dur:p.dur, stagger:0, random:p.random, ease:p.ease, fx:p.fx, color:p.color, style:p.style};
    if (p.name.toLowerCase().indexOf("dissolve") >= 0 || p.name.toLowerCase().indexOf("fade") >= 0) { pp.dx = 0; pp.dy = 0; pp.scale = 108; }
    if (p.name.toLowerCase().indexOf("zoom") >= 0) { pp.dx = 0; pp.dy = 0; pp.scale = 220; }
    if (p.name.toLowerCase().indexOf("wipe") >= 0) { pp.dx = (p.name.toLowerCase().indexOf("right") >= 0 ? 620 : -620); pp.dy = 0; }
    apAnimateLayer(layer, pp, t0, opts, 0, 1, !forceOut ? false : true);
    // transitions read as an entrance by default; Apply As Out flips them
    return note;
}

// ---------- apply ----------
function apApplyInternal(forceOut) {
    if (AP_CURRENT < 0) {
        if (AP_FILTERED.length) apShow(AP_FILTERED[0]);
        else throw new Error("Select a preset from the list first.");
    }
    var p = apPreset(AP_CURRENT);
    var c = apComp();
    var opts = apOpts();
    try { opts.tint = String(ui.get("apTint") || p.color); } catch (e) { opts.tint = p.color; }
    var sel = (c.selectedLayers || []).slice();
    var t0 = apStartTime(c, sel.length ? sel[0] : null, opts);
    var result = "";
    if (p.kind === "background" || p.kind === "synthetic" || p.kind === "shape") {
        result = apGenerate(c, p, t0, opts);
    } else if (p.kind === "sound") {
        result = apSound(c, p, t0, opts);
    } else {
        if (!sel.length) throw new Error("Select at least one layer first (Text presets work best on a text layer).");
        var done = 0, notes = "";
        var order = apOrder(sel.length, opts, apRand(opts.seed));
        for (var i = 0; i < sel.length; i++) {
            var layer = sel[i];
            var lt = apStartTime(c, layer, opts) + order[i] * (p.stagger + opts.extraStagger);
            if (p.kind === "image") { notes += apImage(c, layer, p, lt, opts); done++; }
            else if (p.kind === "transition") { notes += apTransition(c, layer, p, lt, opts, forceOut); done++; }
            else if (p.kind === "behavior" && p.style !== "scramble" && p.style !== "buzz" && p.style !== "framenum" && p.style !== "timecode" && p.style !== "randnum") {
                notes += " " + apBehavior(c, layer, p, lt, opts); done++;
            } else if ((p.style === "scramble" || p.style === "typewriter" || p.style === "buzz" ||
                        p.style === "framenum" || p.style === "timecode" || p.style === "randnum") && apIsText(layer)) {
                if (apTextSpecial(c, layer, p, lt, opts)) done++;
                else { apAnimateLayer(layer, p, lt, opts, i, sel.length, forceOut); done++; }
            } else if ((p.kind === "text-in" || p.kind === "text-out") && opts.split && apIsText(layer)) {
                var made = apSplitText(c, layer, p, lt, opts, forceOut);
                if (made) { done += made; notes += " split into " + made + " " + p.unit + " layers;"; }
                else { apAnimateLayer(layer, p, lt, opts, i, sel.length, forceOut); notes += apTryEffect(layer, p, opts); done++; }
            } else {
                apAnimateLayer(layer, p, lt, opts, i, sel.length, forceOut);
                notes += apTryEffect(layer, p, opts);
                done++;
            }
        }
        result = "applied to " + done + " layer(s)." + notes;
    }
    if (opts.markers && c.addMarker && p.kind !== "sound") {
        try { c.addMarker(t0, p.name, p.color); } catch (e) {}
    }
    var recent = [];
    try { recent = storage.get("ap.recent", []) || []; } catch (e) {}
    recent.unshift(p.name);
    recent = recent.slice(0, 5);
    try { storage.set("ap.recent", recent); ui.setText("apRecent", "Recent: " + recent.join(", ")); } catch (e) {}
    apStatus(p.name + ": " + result);
    return result;
}
function apApply() { return apGuard("Apply", function () { return apApplyInternal(false); }); }
function apApplyOut() { return apGuard("Apply As Out", function () { return apApplyInternal(true); }); }
