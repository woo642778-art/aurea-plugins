"""Which group of AUREA's own effect browser a plugin belongs to (the numbers are the raw values of AUREA 1.2.5's FxEffectGroup)."""
import re

LIGHT, HALO, EDGE, BLUR, DISTORT, PROCEDURAL, THREE_D, MOTION, REPEAT, MATTE = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
VISIBILITY, TEXT, STYLIZE, FILM, GLITCH, TIME, AUDIO, UTILITY, OTHER = 11, 12, 13, 14, 15, 16, 17, 18, 20
NAMES = {LIGHT: "color_light", HALO: "halos_reflections", EDGE: "draw_edge", BLUR: "blur", DISTORT: "distort", PROCEDURAL: "procedural",
         THREE_D: "3d", MOTION: "motion", REPEAT: "repeat", MATTE: "matte", VISIBILITY: "visibility", TEXT: "text", STYLIZE: "stylize",
         FILM: "video_film", GLITCH: "glitch", TIME: "time", AUDIO: "audio", UTILITY: "utility", OTHER: "other"}

# A name that says plainly what the effect does wins over the pack it came from. The first match counts.
CLEAR = [(g, re.compile(p, re.I)) for g, p in (
    (TEXT, r"\b(texts?|typo\w*|type(writer|face)?|titles?|subtitles?|captions?|letters?|fonts?|glyphs?|handwriting|odometer|numbers|timecode|lower thirds?)\b|typewriter"),
    (MATTE, r"\b(matte|key(er|ing|light)?|(chroma|luma|color|screen|spill|linear|difference)[ -]?key\w*|spill|unmult|roto\w*|masks?|masking|choker|ultimatte|crop|feather\w*)\b"),
    (GLITCH, r"glitch|datamosh|\bdata ?bend|\bjpe?g ?damage|corrupt\w*|\b(dead pixel|digital (collapse|damage)|pixel sort\w*|bad signal|interference|malfunction)\b"),
    (VISIBILITY, r"\b\w*(wipes?|dissolves?)\b|crossfade|\btransitions?\b|\b(fades?|blink|flicker\w*|opacity|blinds|reveal|burn film|paper burn|jaws|iris)\b"),
    (FILM, r"\b(film\w*|vhs\w*|crt\w*|super ?8|8 ?mm|16 ?mm|35 ?mm|vintage|retro|old (tv|movie)|tv|grain|scan ?lines?|interlac\w*|deinterlac\w*|telecine|cine\w*|tape|broadcast|video look|camcorder|dust|letterbox)\b"),
    (BLUR, r"\b(re ?fine|detail|sharp)\b|\w*blur\w*|defocus|sharpen\w*|unsharp|bokeh|\b(rack|soft|out of|deep) focus\b|lenscare|denoise\w*|noise reduction|\b(median|minimax|soften|tilt shift|beauty|smooth skin|skin smooth\w*)\b"),
    (HALO, r"glow\w*|flares?\b|\b(rays?|halation|bloom|glint|star ?light|star ?glint|starburst|streaks?|god ?rays?|volumetric|lens dirt|anamorphic|light (leak|sweep|wrap|burst|beams?|streaks?)s?|spotlights?|spinning light|optical glare|glare|reflect\w*|mirror (ball|floor)|saber|neon|sparkles?|caustics?|diffusion|pro-mist|halo)\b"),
    (REPEAT, r"kaleid\w*|\b(tiles?|tiler|tiling|motion tile|repeat\w*|mirror|droste|clone\w*|grid clone|multi ?split|split screen|infinite zoom|mosaic plane)\b"),
    (TIME, r"\b(echo\w*|time\w*|trails?|posterize time|frame (blend|hold|rate)|slow ?mo\w*|speed ramp|retime|slit ?scan|freeze|temporal|kronos|twixtor)\b"),
    (THREE_D, r"\b(3d|extrude\w*|cube|sphere\w*|cylinder|torus|cone|pyramid|raymarch\w*|corner pin|perspective|card (dance|flip)|parallax|depth|skybox|globe|planet|orb)\b"),
    (EDGE, r"\b(edges?|outlines?|contours?|sketch\w*|pencil|crayon|crosshatch|hatch\w*|strokes?|ink|engrav\w*|drawn?|drawing|scribble|chalk|bevel\w*|emboss\w*|cartoon\w*|toon\w*|comic\w*)\b"),
    (MOTION, r"\w*shake\w*|\b(spin|swing|wiggle\w*|bounce|bob|oscillate|orbit|pulse size|squash|stretch out|rotate|jitter|twitch|handheld|earthquake|stabili[sz]\w*|warp stabilizer|trackers?|tracking|camera (move|mapper|tracker)|overshoot|wobble|offset|transform|slide (in|out)|zoom (in|out))\b"),
)]
# The word a pack already uses for its own section.
SECTION = {"color": LIGHT, "distort": DISTORT, "procedural": PROCEDURAL, "transform": MOTION, "move": MOTION, "3d": THREE_D, "blur": BLUR,
           "drawing": EDGE, "matte": MATTE, "key": MATTE, "opacity": VISIBILITY, "stylize": STYLIZE, "repeat": REPEAT, "text": TEXT,
           "sapphire": STYLIZE, "bullet": LIGHT, "audio": AUDIO}
LOOSE = [(g, re.compile(p, re.I)) for g, p in (
    (LIGHT, r"\b(colou?rs?|colou?rize|hue|saturation|curves?|levels|exposure|gamma|contrast|bright\w*|tint|tritone|duotone|gradient map|luts?|looks?|grad(e|ing)|white balance|temperature|vibrance|threshold|poster\w*|invert|solarize|channels?|black (&|and) white|monochrome|equalize|tone\w*|shadows?|highlights?|balance|blend|sepia|relight\w*|lights?|lighting|fluorescent|filter|sunset|dawn|twilight|vignette|rainbow|polari[sz]er|haze|fog|cross processing|bleach|gels?)\b|colou?r"),
    (DISTORT, r"\b(warp\w*|distort\w*|bulge|twirl|twist\w*|ripple\w*|waves?|swirl|pinch|displace\w*|lens|turbulen\w*|liquify|melt\w*|refract\w*|bend\w*|magnif\w*|fish ?eye|polar|squeeze|smear|scatter\w*|shatter\w*|heat|bump|glass\w*|water|drops?|droplets?|page (turn|curl|peel)|flag|skew|lattice|mesh|flexor|shards?|vortex)\b|warp|distort"),
    (PROCEDURAL, r"\b(noise|fractal\w*|particles?|gradients?|ramp|clouds?|fire|flames?|smoke|snow\w*|rain|stars?|lightning|electric\w*|plasma|cell(ular)?|pattern|generat\w*|checker\w*|grid|lines?|circles?|nebula|aurora|texture\w*|background|explosion|bubbles|confetti|sparks?|wood|marble|clouds|hex\w*|voronoi|galaxy|tunnel|energy|beams?|laser|weather|lava|solid)\b|noise|partic"),
    (STYLIZE, r"\b(mosaic|pixel\w*|half ?tone\w*|dots?|paint\w*|oil|watercolou?r|dither\w*|ascii|led|stipple|low poly|matrix|hologra\w*|art\w*|stylize\w*|prism\w*|style|threads|emulat\w*|canvas|woven|embroider\w*|triangulat\w*|x-?ray)\b|pixel|halftone"),
    (MOTION, r"\b(move|motion|roll|tumble|push|slide|swap|zoom|pan|physics|spring|elastic|rig\w*|speed|velocity|position|scale|rotation|animat\w*|camera|whip|slam|flip|spins?|flutter|drift)\b"),
    (UTILITY, r"\b(control|utility|tool\w*|fix\w*|repair|remov\w*|restor\w*|upscal\w*|resi[sz]e|convert\w*|transform cs|aces|viewer|scope|vectorscope|map|import\w*|export\w*|render\w*|layer\w*|comp\w*|project|manager|browser|expression\w*|script\w*|codec\w*|template\w*|preset\w*|pack|bundle|library|dead pixel|calibrat\w*|safe|guide\w*|ai)\b"),
)]


def group(m):
    """The group of a plugin.json."""
    kind = m.get("kind", "shader")
    if kind == "audio" or m.get("audio"):
        return AUDIO
    if kind == "shader3d":
        return THREE_D
    n = m["name"]
    n = n if isinstance(n, str) else n.get("en") or next(iter(n.values()))
    n = re.sub(r"^(S_|F_|T_|YY_|F's |BCC\+? |CC |CI |OLM |Uni\.|NodeVideo |Resolve |Premiere |BAO |Omino |PSOFT |AEJuice )", "", n.replace("·", " ")).replace("_", " ")
    n = re.sub(r"\((\w+ )*(motion|capcut|blurrr|am|nv|olm|custom|legacy|cycore|sapphire)[^)]*\)|\[[^]]*\]", " ", n, flags=re.I)
    n = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n)
    for g, p in CLEAR:
        if p.search(n):
            return g
    last = (m.get("category") or "").lower().split(" ")[-1]
    if last in SECTION:
        return SECTION[last]
    for g, p in LOOSE:
        if p.search(n):
            return g
    d = m.get("description") or ""
    d = d if isinstance(d, str) else d.get("en") or next(iter(d.values()), "")
    d = d.split("Independent counterpart")[0]
    for g, p in LOOSE:
        if p.search(d):
            return g
    return OTHER
