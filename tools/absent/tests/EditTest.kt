package app.absentmotion.plus
import android.content.Desk
import app.absentmotion.editor.*
import app.absentmotion.desk.DeskAppState

import app.absentmotion.media.mediaDeclaration
import app.absentmotion.model.*
import app.absentmotion.platform.Uri
import app.absentmotion.audio.*
import java.io.File
import javax.imageio.ImageIO
import kotlin.math.*
import kotlinx.coroutines.*
suspend fun app_audio(c: app.absentmotion.platform.Context, u: Uri) = audioDeclaration(c, u, "audio/x-wav")
var bad = 0
fun ok(name: String, v: Boolean, more: Any? = "") { println((if (v) "ok   " else "FAIL ") + name + " " + more); if (!v) bad++ }
fun main(a: Array<String>) {
    val S = File(a[0]); val out = File(S, "uitest/out").also { it.mkdirs() }
    runBlocking {
        val app = DeskAppState()
        val ctx = Desk.context
        fun uri(f: String) = Uri.parse(File(S, "media/$f").toURI().toString())
        suspend fun media(f: String, m: String) = (if (m.startsWith("audio")) app_audio(ctx, uri(f)) else mediaDeclaration(ctx, uri(f), m))!!
        val song = media("song.wav", "audio/x-wav"); val clip = media("clip.mp4", "video/mp4"); val photo = media("photo.png", "image/png")
        var s = Scene.create("Plus test", 1080, 1920, 30, 0xFF202428.toInt())
        s = s.audioLayer(song, 0).let { s.add(it!!, listOf(song)) }
        s = s.videoLayer(clip, 0).let { s.add(it!!, listOf(clip)) }
        val id = app.store.create(s)
        val st = app.openNow(id)!!
        suspend fun png(name: String, ms: Int = st.timeMs, scene: Scene = st.scene): java.awt.image.BufferedImage { val f = File(out, "$name.png"); check(st.engine.stillPng(scene, ms, scene.width / 2, scene.height / 2, f)) { name }; return ImageIO.read(f) }
        val sound = st.scene.layers.first { it.kind == "audio" }; val video = st.scene.layers.first { it.mediaFill?.video == true }
        // silence of the clip: 0.8 s pauses every 2 s
        val lv = readLevels(ctx, st.scene, video)!!
        val pauses = findPauses(lv.of(SoundBand.All), 0.45f, 400, 80)
        val cut = st.scene.withoutPauses(video.id, pauses, true)
        ok("silence", cut.cuts == 3 && abs(cut.removedMs - 3 * 640) < 260, "${cut.cuts} ${cut.removedMs}")
        png("silence", 1500, cut.scene)
        // beats
        val beats = analyzeLayerBeats(ctx, st.scene, sound)
        val times = beats.pick(BeatBand.All, BeatMode.Beats, 0.5f).map { it.atMs }
        ok("tempo", tempoOf(times)?.first?.let { abs(it - 120) < 0.5f } == true, tempoOf(times))
        val edges = beatEdges(sound, times, 2)
        val beatScene = st.scene.cutToBeat(listOf(video.id), edges, true, true, BeatHitLook.Zoom)
        ok("beat cut", beatScene.layers.count { it.mediaFill?.video == true } == edges.size - 1, "${beatScene.layers.size} layers, ${edges.size} edges")
        png("beat", 3000, beatScene)
        // sound to scale
        val low = readLevels(ctx, st.scene, sound)!!
        val curve = followSound(low.of(SoundBand.Low), Follow(1f, 0.1f, 5f, 150f, true, false))
        val moved = st.scene.withSoundMotion(video.id, PropRef.Scale, 0, 50f, 1, 0, curve)
        val l = moved.layer(video.id)!!
        ok("sound motion", l.shownAt(Channel.Scale, 1030, 30)[0] > video.shownAt(Channel.Scale, 0, 30)[0] + 25, "${l.shownAt(Channel.Scale, 1030, 30)[0]} ${l.shownAt(Channel.Scale, 1450, 30)[0]}")
        // follow
        val t0 = System.nanoTime()
        val found = st.scene.findSubject(ctx, video) {}
        ok("follow subject", found != null, "person ${found?.person} ${found?.spots?.size} ${(System.nanoTime() - t0) / 1000000} ms")
        val fol = st.scene.withFollow(video.id, found!!, 1f, 0.5f)
        for (ms in listOf(0, 2000, 5900)) { val i = png("follow$ms", ms, fol); val bg = 0xFF202428.toInt(); ok("follow fills $ms", listOf(1 to 1, i.width - 2 to 1, 1 to i.height - 2, i.width - 2 to i.height - 2).none { (x, y) -> i.getRGB(x, y) == bg }) }
        // files
        for (f in listOf("t8.psd", "t16.psd", "raw.psd", "big.psb", "cmyk.psd")) { val p = runCatching { readPsd(File(S, "media/$f").readBytes()) }; ok(f, p.isSuccess, p.exceptionOrNull() ?: p.getOrNull()!!.let { "${it.width}x${it.height} " + it.layers.map { l -> "${l.name} ${l.left},${l.top} ${l.width}x${l.height} ${l.blend}" } }) }
        val blank = Scene.create("psd", 400, 300, 30, 0)
        val st2 = app.openNow(app.store.create(blank))!!
        val err = st2.importPsd(ctx, uri("t8.psd")) {}
        ok("psd import", err == null && st2.scene.layers.size == 3, "${err?.en} ${st2.scene.layers.map { it.label }}")
        val f = File(out, "psd.png"); st2.engine.stillPng(st2.scene, 0, 400, 300, f)
        // lut
        val shape = st2.scene.layers.first().id
        val e2 = st2.importLut(ctx, uri("swap.cube"), setOf(shape))
        ok("lut", e2 == null && st2.scene.layer(shape)!!.effects.size == 1, "${e2?.en} ${st2.scene.layer(shape)!!.effects.map { it["id"] }}")
        st2.engine.stillPng(st2.scene, 0, 400, 300, File(out, "lut.png")); ImageIO.read(File(out, "lut.png")).getRGB(100, 80).let { ok("lut colour", (it and 255) > 240 && (it shr 16 and 255) < 10, Integer.toHexString(it)) }
        // a table that changes nothing leaves the picture as it was, and a look matches the sums done by hand
        run {
            fun cube(n: Int, f: (Float, Float, Float) -> String) = "LUT_3D_SIZE $n\n" + buildString { for (b in 0 until n) for (g in 0 until n) for (q in 0 until n) appendLine(f(q / (n - 1f), g / (n - 1f), b / (n - 1f))) }
            val big = Scene.create("lut", 640, 640, 30, 0).let { x -> x.add(x.imageLayer(photo, 0, 2)!!, listOf(photo)) }
            val sx = app.openNow(app.store.create(big))!!
            val before = File(out, "photo0.png"); sx.engine.stillPng(sx.scene, 0, 640, 640, before)
            fun gap(f: File, want: (Int) -> IntArray): Double { val x = ImageIO.read(before); val y = ImageIO.read(f); var m = 0.0; var n = 0; for (i in 0 until 640 step 3) for (j in 0 until 640 step 3) { val w = want(x.getRGB(i, j)); val g = y.getRGB(i, j); for (c in 0..2) { m += abs(w[c] - (g shr 16 - 8 * c and 255)); n++ } }; return m / n }
            fun rgb(v: Int) = intArrayOf(v shr 16 and 255, v shr 8 and 255, v and 255)
            for ((name, text) in listOf("same" to cube(33) { a, b, c -> "$a $b $c" }, "look" to cube(25) { a, b, c -> "${c * c} ${b * 0.5f + 0.25f} ${1 - a}" })) {
                val f = File(S, "media/$name.cube").apply { writeText(text) }
                val base = sx.scene
                ok("lut $name", sx.importLut(ctx, uri(f.name), setOf(base.layers.last { it.kind != "audio" }.id)) == null)
                val o = File(out, "lut-$name.png"); sx.engine.stillPng(sx.scene, 0, 640, 640, o)
                val d = gap(o) { v -> val (a, b, c) = rgb(v); if (name == "same") intArrayOf(a, b, c) else intArrayOf((c / 255.0 * c).roundToInt(), (b * 0.5 + 63.75).roundToInt(), 255 - a) }
                ok("lut $name exact", d < 1.2, d)
                sx.edit { base }
            }
        }
        val e3 = st2.sceneToPhoto(ctx, 2); ok("photo", e3 == null && st2.scene.layers.size == 4, e3?.en)
        // physics with the real corners
        val w = Scene.create("fall", 1080, 1920, 30, 0xFFFFFFFF.toInt())
        var ws = w
        for (i in 0 until 9) ws = ws.add(Layer(XmlNode("shape", linkedMapOf("id" to "${100 + i}", "label" to "Box $i", "startTime" to "0", "endTime" to "4000", "fillType" to "color", "s" to ".rect"),
            listOf(XmlNode("fillColor", mapOf("value" to String.format("#ff%02x%02x%02x", 40 + 25 * i, 90, 230 - 20 * i)))))).withTransform("location", 250f + 260f * (i % 3), 200f + 230f * (i / 3), 0f).withProp("size", "vec2", 60f + 12 * i, 70f).withTransform("rotation", 12f * i))
        val st3 = app.openNow(app.store.create(ws))!!
        val quads = ws.layers.associate { it.id to st3.engine.layerQuad(it.id, 0)!! }
        println("quad " + quads[107]!!.joinToString(" "))
        png("fall0", 0, st3.scene)
        val fell = st3.scene.withPhysics(quads, emptySet(), 0, Fall(spread = 200f))
        println("keys ${fell.layers.map { it.node.countKeyframes() }}")
        png("fall1", 700, fell); png("fall2", 3900, fell)
        val st4 = app.openNow(app.store.create(fell))!!
        val q = fell.layers.map { st4.engine.layerQuad(it.id, 3900)!! }
        fun deep(a: FloatArray, b: FloatArray): Float { var d = 1e9f; for (p in listOf(a, b)) for (i in 0..1) { var x = p[2 * i + 2] - p[2 * i]; var y = p[2 * i + 3] - p[2 * i + 1]; val l = hypot(x, y); x /= l; y /= l
            fun f(z: FloatArray) = (0..3).map { z[2 * it] * x + z[2 * it + 1] * y }
            val gap = min(f(a).max() - f(b).min(), f(b).max() - f(a).min())
            d = min(d, gap) }
            return d }
        val worst = q.indices.flatMap { i -> (i + 1 until q.size).map { deep(q[i], q[it]) } }.max()
        ok("fall keeps boxes apart", worst < 6, worst)
        ok("fall stays inside", q.all { z -> (0..3).all { z[2 * it] in -6f..1086f && z[2 * it + 1] < 1926f } })
        // ring: every copy points outwards
        run { val (r, made) = ws.layer(100)!!.let { ws.withArray(100, ArrayPlan(true, 8, 1, 0f, 0f, 300f, true, 0, false), 0) }; val st5 = app.openNow(app.store.create(r))!!
            fun top(id: Long): Pair<Float, Float> { val z = kotlinx.coroutines.runBlocking { st5.engine.layerQuad(id, 0)!! }; return (z[0] + z[2]) / 2 to (z[1] + z[3]) / 2 }
            val cx = 250f; val cy = 200f + 300f
            ok("ring points out", made.all { val (x, y) = top(it); abs(hypot(x - cx, y - cy) - 370f) < 1.5f }, made.map { top(it).let { (x, y) -> hypot(x - cx, y - cy) } }) }
        // words
        val text = Layer(XmlNode("text", linkedMapOf("id" to "500", "label" to "T", "startTime" to "0", "endTime" to "4000", "size" to "90", "align" to "center", "wrapWidth" to "900"), listOf(XmlNode("content", text = "one two 셋째 단어"), XmlNode("fillColor", mapOf("value" to "#ff000000"))))).withTransform("location", 540f, 960f, 0f)
        val ts = w.add(text)
        val (wo, made) = ts.withWords(500, WordPart.Word, WordTiming.Even, false, true)
        ok("words", made.size == 4 && wo.layer(500) == null && made.map { wo.layer(it)!!.startTime } == listOf(0, 1000, 2000, 3000), made.map { wo.layer(it)!!.let { l -> "${l.content} ${l.startTime}-${l.endTime}" } })
        png("words", 2500, wo)
        // the whole thing survives writing and reading
        for ((n, x) in listOf("beat" to beatScene, "cut" to cut.scene, "sound" to moved, "follow" to fol, "fall" to fell, "words" to wo)) { val a = Scene.parse(x.toXml()); val b = Scene.parse(a.toXml()); ok("file $n", a.layers.map { it.node } == b.layers.map { it.node } && a.layers.size == x.layers.size && a.layers.zip(x.layers).all { (p, q) -> p.node.countKeyframes() == q.node.countKeyframes() && p.startTime == q.startTime && p.endTime == q.endTime }) }
        println(if (bad == 0) "ALL OK" else "$bad FAILED")
    }
    Runtime.getRuntime().halt(0)
}
