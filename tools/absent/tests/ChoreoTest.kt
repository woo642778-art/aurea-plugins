package app.absentmotion.plus
import android.content.Desk
import app.absentmotion.audio.*
import app.absentmotion.desk.DeskAppState
import app.absentmotion.editor.*
import app.absentmotion.model.*
import app.absentmotion.platform.Uri
import java.io.File
import kotlin.math.*
import kotlinx.coroutines.*
object ChoreoT {
    var bad = 0
    fun ok(n: String, v: Boolean, m: Any? = "") { println((if (v) "ok   " else "FAIL ") + n + " " + m); if (!v) bad++ }
    fun rect(id: Int, x: Float, y: Float, w: Float, h: Float, c: String, px: Float = 0f, py: Float = 0f, more: List<XmlNode> = emptyList(), end: Int = 5000, start: Int = 0) =
        Layer(Scene.parse("<scene title=\"t\" width=\"9\" height=\"9\" fps=\"30\" totalTime=\"9\"><shape id=\"$id\" label=\"r$id\" startTime=\"$start\" endTime=\"$end\" s=\".rect\" fillType=\"color\"><transform><location value=\"$x,$y,0\"/><pivot value=\"$px,$py\"/></transform><fillColor value=\"$c\"/><property name=\"size\" type=\"vec2\" value=\"$w,$h\"/></shape></scene>").layers.single().node)
    @JvmStatic fun main(a: Array<String>) { val S = File(a[0]); val out = File(S, "uitest/out"); runBlocking {
        val app = DeskAppState(); val ctx = Desk.context
        suspend fun open(s: Scene) = app.openNow(app.store.create(s))!!
        suspend fun quad(st: EditorState, id: Long, ms: Int) = st.engine.layerQuad(id, ms)!!
        fun mid(q: FloatArray) = (q[0] + q[2] + q[4] + q[6]) / 4 to (q[1] + q[3] + q[5] + q[7]) / 4
        // formations
        var s = Scene.create("dance", 1080, 1080, 30, 0xFF202428.toInt())
        for (i in 0 until 12) s = s.add(rect(100 + i, 90f + i * 80, 900f, 60f, 60f, "#ff%02x80ff".format(i * 20)), emptyList())
        val st = open(s); val ids = st.scene.layers.map { it.id }
        val centres = ids.associateWith { mid(quad(st, it, 0)).toList().toFloatArray() }
        val fast = System.nanoTime()
        val how = Dance(listOf(Formation.Ring, Formation.Heart, Formation.Star), listOf(30, 60, 90, 120), 400f, 400f, 0f, 0.6f, 0.5f, 15f, 0.5f, Glide.Smooth, true)
        val d = st.scene.withDance(ids, centres, 0, how)
        println("dance ms " + (System.nanoTime() - fast) / 1000000)
        val sd = open(d)
        for ((k, ms) in listOf(1000, 2000, 3000).withIndex()) {
            val worst = ids.withIndex().maxOf { (i, id) -> val (px, py) = how.poses[k].place(i, 12); val m = mid(quad(sd, id, ms)); hypot(m.first - 540 - px * 400, m.second - 540 - py * 400) }
            ok("formation $k", worst < 1.5, worst)
            sd.engine.stillPng(sd.scene, ms, 360, 360, File(out, "dance$k.png"))
        }
        ok("home", ids.maxOf { id -> val m = mid(quad(sd, id, 4000)); val c = centres.getValue(id); hypot(m.first - c[0], m.second - c[1]) } < 1.5)
        ok("start", ids.maxOf { id -> val m = mid(quad(sd, id, 0)); val c = centres.getValue(id); hypot(m.first - c[0], m.second - c[1]) } < 0.5)
        for (f in Formation.entries) for (n in listOf(1, 2, 5, 12, 100)) for (i in 0 until n) { val (x, y) = f.place(i, n); if (!(abs(x) <= 1.05 && abs(y) <= 1.05)) { ok("place $f $n $i", false, "$x $y") } }
        ok("keys", d.layers.all { it.node.countKeyframes() in 4..220 }, d.layers.map { it.node.countKeyframes() })
        // limb
        for (flip in listOf(false, true)) for (parented in listOf(false, true)) {
            var l = Scene.create("limb", 1080, 1080, 30, 0xFF202428.toInt())
            l = l.add(rect(201, 540f, 440f, 60f, 200f, "#ffff8040", 0f, -100f), emptyList())
            l = l.add(rect(202, 540f, 640f, 40f, 180f, "#ff40a0ff", 0f, -90f), emptyList())
            var g = rect(203, 540f, 540f, 30f, 30f, "#ffffffff")
            g = g.withElement(PropRef.Location, XmlNode("location").withKeyframes(listOf(Keyframe(0f, "640,640,0"), Keyframe(0.3f, "800,300,0", "linear"), Keyframe(0.6f, "300,400,0", "linear"), Keyframe(1f, "560,1000,0", "linear"))))
            l = l.add(g, emptyList())
            val sl = open(l); if (!flip && !parented) println("quad lower " + quad(sl, 202, 0).toList() + " upper " + quad(sl, 201, 0).toList())
            if (parented) l = sl.scene.parented(listOf(202L), 201L).first
            val sp = open(l)
            val r = sp.scene.withLimb(201, 202, 203, quad(sp, 202, 0), 0, flip)
            ok("limb made", r != null); if (r == null) continue
            val sr = open(r); var worst = 0.0; var joint = 0.0; var reachable = 0
            fun along(q: FloatArray, f: Float): Pair<Float, Float> { val ax = (q[0] + q[2]) / 2; val ay = (q[1] + q[3]) / 2; return ax + ((q[4] + q[6]) / 2 - ax) * f to ay + ((q[5] + q[7]) / 2 - ay) * f }
            val sh = along(quad(sr, 201, 0), 0.25f)
            for (ms in 0..4900 step 100) {
                val u = quad(sr, 201, ms); val w = quad(sr, 202, ms); val t = mid(quad(sr, 203, ms))
                val elbow = along(u, 0.75f); val top = along(w, 0.25f); val tip = (w[4] + w[6]) / 2 to (w[5] + w[7]) / 2
                joint = max(joint, hypot((elbow.first - top.first).toDouble(), (elbow.second - top.second).toDouble()))
                val far = hypot((t.first - sh.first).toDouble(), (t.second - sh.second).toDouble())
                if (far in 72.0..468.0) { reachable++; worst = max(worst, hypot((tip.first - t.first).toDouble(), (tip.second - t.second).toDouble())) }
                if (ms % 1500 == 0) sr.engine.stillPng(sr.scene, ms, 360, 360, File(out, "limb$flip$parented$ms.png"))
            }
            ok("limb reaches flip=$flip parented=$parented", worst < 2.0 && joint < 1.0 && reachable > 20, "$worst joint $joint n $reachable keys ${r.layer(201)!!.node.countKeyframes()} ${r.layer(202)!!.node.countKeyframes()}")
        }
        // steps
        val before = sd.scene; val id0 = ids[3]; val stepped = before.withSteps(id0, 3)
        val e = (0..100).maxOf { f -> val want = before.layer(id0)!!.rawAt(Channel.Position, before.frameStart(f / 3 * 3), 30); val got = stepped.layer(id0)!!.rawAt(Channel.Position, stepped.frameStart(f), 30); max(abs(want[0] - got[0]), abs(want[1] - got[1])) }
        ok("steps", e < 0.05f, e)
        // tempo
        fun uri(f: String) = Uri.parse(File(S, "media/$f").toURI().toString())
        val one = audioDeclaration(ctx, uri("song.wav"), "audio/x-wav")!!; val two = audioDeclaration(ctx, uri("song100.wav"), "audio/x-wav")!!
        var t = Scene.create("tempo", 1080, 1080, 30, 0); t = t.add(t.audioLayer(one, 0)!!, listOf(one)); t = t.add(t.audioLayer(two, 700)!!, listOf(two))
        val tt = open(t); val la = tt.scene.layers.first { it.label.startsWith("song.") || it.soundUri!!.endsWith("song.wav") }; val lb = tt.scene.layers.first { it.id != la.id }
        suspend fun beat(sc: Scene, x: Layer) = tempoOf(analyzeLayerBeats(ctx, sc, x).pick(BeatBand.All, BeatMode.Beats, 0.5f).map { it.atMs })
        val ba = beat(tt.scene, la)!!; val bb = beat(tt.scene, lb)!!; println("$ba $bb")
        for ((tog, rep) in listOf(false to false, true to true)) {
            val m = tt.scene.withTempoOf(la.id, lb.id, tempoRatio(ba.first, bb.first), 60000.0 / ba.first, ba.second.toDouble(), bb.second.toDouble(), tog, rep)
            val nb = m.layer(lb.id)!!; val after = beat(m, nb)
            val step = 60000.0 / ba.first; val off = ((nb.startTime + after!!.second - la.startTime - ba.second).toDouble()).mod(step).let { min(it, step - it) }
            ok("tempo same $tog", abs(after.first - ba.first) < 0.7 && off < 35, "$after off $off start ${nb.startTime} end ${nb.endTime} of ${la.endTime} speed ${nb.layerSpeed()}")
            if (rep) ok("repeats", nb.endTime == la.endTime)
        }
        println(if (bad == 0) "ALL OK" else "$bad BAD")
    }; System.exit(0) } }
