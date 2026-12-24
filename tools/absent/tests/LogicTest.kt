package app.absentmotion.plus
import app.absentmotion.model.*
import kotlin.math.*
var bad = 0
fun check(name: String, ok: Boolean, more: Any? = null) { if (!ok) { bad++; println("FAIL $name $more") } else println("ok   $name") }
fun sc(layers: String, fps: Int = 30, extra: String = "") = Scene.parse("""<scene title="T" width="1000" height="500" fps="$fps" totalTime="9999" bgcolor="#ff000000"><media uri="v" duration="20000000" width="640" height="360"/>$extra$layers</scene>""")
fun shape(id: Int, a: Int, b: Int, body: String = "", attrs: String = "") = """<shape id="$id" label="L$id" startTime="$a" endTime="$b" fillType="color" s=".rect" $attrs><transform><location value="100,200,0"/>$body</transform><property name="size" type="vec2" value="50,50"/></shape>"""
fun video(id: Int, a: Int, b: Int, inT: Int, attrs: String = "") = """<shape id="$id" label="V$id" startTime="$a" endTime="$b" fillType="media" fillVideo="v" inTime="$inT" outTime="${inT + b - a + 1}" mediaFillMode="fill" s=".rect" $attrs><property name="size" type="vec2" value="50,50"/></shape>"""
fun main() {
    // pauses
    val rate = SOUND_RATE
    val track = LevelMeterTrack()
    fun tone(ms: Int, hz: Double, amp: Double, noise: Double) { val n = rate * ms / 1000; val r = java.util.Random(4); track.add(FloatArray(n) { (amp * sin(2 * PI * hz * it / rate) + noise * r.nextGaussian()).toFloat() }, n) }
    tone(1000, 440.0, 0.3, 0.002); tone(800, 440.0, 0.0, 0.002); tone(1200, 440.0, 0.3, 0.002); tone(100, 440.0, 0.0, 0.002); tone(900, 440.0, 0.3, 0.002)
    val lv = track.finish()
    check("levels", lv.size == 400, lv.size)
    val p = findPauses(lv.of(SoundBand.All), 0.5f, 300, 50)
    check("one pause", p.size == 1 && abs(p[0].first - 1050) <= 20 && abs(p[0].last - 1750) <= 20, p)
    check("short pauses", findPauses(lv.of(SoundBand.All), 0.5f, 80, 0).size == 2)
    check("silent file has none", findPauses(FloatArray(500), 0.5f, 300, 50).isEmpty())
    check("steady file has none", findPauses(FloatArray(500) { 0.2f }, 0.5f, 300, 50).isEmpty())
    val b = LevelMeterTrack(); for (hz in listOf(80.0, 1000.0, 8000.0)) b.add(FloatArray(rate) { (0.3 * sin(2 * PI * hz * it / rate)).toFloat() }, rate)
    val lb = b.finish(); fun e(k: SoundBand, s: Int) = lb.of(k)[s * 100 + 50]
    check("bands", e(SoundBand.Low, 0) > 3 * e(SoundBand.Low, 1) && e(SoundBand.Mid, 1) > 3 * e(SoundBand.Mid, 0) && e(SoundBand.High, 2) > 3 * e(SoundBand.High, 1), lb.bands.mapValues { (k, _) -> (0..2).map { e(k, it) } })
    // cut silence
    val s = sc(video(1, 0, 5999, 1000) + shape(2, 1000, 1500) + shape(3, 6000, 6999), extra = """<bookmark t="4000"/>""")
    val r = s.withoutPauses(1, listOf(0 until 500, 2000 until 3000, 5500 until 6000), true)
    println(r.scene.layers.map { listOf(it.id, it.startTime, it.endTime, it.node["inTime"], it.node["outTime"]) }); println(r.scene.bookmarks)
    val v = r.scene.layers.filter { it.kind == "shape" && it.mediaFill != null }.sortedBy { it.startTime }
    check("cut count", r.cuts == 3 && v.size == 2 && r.removedMs == 2000, listOf(r.cuts, r.removedMs))
    check("closed gap", v[0].startTime == 0 && v[0].endTime == 1499 && v[1].startTime == 1500 && v[1].endTime == 3999)
    check("media", v[0].node["inTime"] == "1500" && v[1].node["inTime"] == "4000")
    check("later layer moved", r.scene.layer(3)!!.startTime == 4000)
    check("earlier end", r.scene.layer(2)!!.startTime == 500, r.scene.layer(2)!!.startTime)
    check("bookmark", r.scene.bookmarks == listOf(2500), r.scene.bookmarks)
    check("all silent stays", s.withoutPauses(1, listOf(0 until 6000), true).cuts == 0)
    // mask
    val m = sc(shape(1, 0, 2999) + shape(2, 0, 2999, attrs = """clippingMask="true"""")).withoutPauses(1, listOf(1000 until 2000), false)
    println(m.scene.layers.map { listOf(it.id, it.startTime, it.endTime, it.node["clippingMask"]) })
    check("mask halves", m.scene.layers.size == 4 && m.scene.layers.map { it.startTime } == listOf(0, 0, 1000, 1000))
    // cut to beat
    val song = """<audio id="9" label="S" startTime="0" endTime="3999" src="a"/>"""
    val q = sc(video(1, 0, 999, 0) + shape(2, 2000, 4000) + song)
    val edges = beatEdges(q.layer(9)!!, listOf(500.0, 1000.0, 1500.0, 2000.0, 2500.0, 3000.0, 3500.0), 1)
    check("edges", edges == listOf(0, 500, 1000, 1500, 2000, 2500, 3000, 3500, 4000), edges)
    val c = q.cutToBeat(listOf(1, 2), edges, true, true, BeatHitLook.Flash)
    println(c.layers.map { listOf(it.kind, it.label, it.startTime, it.endTime, it.node["inTime"], it.node["outTime"]) })
    val cl = c.layers.filter { it.label.startsWith("V") || it.label.startsWith("L") }
    check("8 clips no gaps", cl.size == 8 && cl.zipWithNext().all { (x, y) -> x.endTime + 1 == y.startTime } && cl.last().endTime == 3999)
    check("ids unique", c.layers.map { it.id }.toSet().size == c.layers.size)
    check("video goes on", cl[2].node["inTime"] == "501" || cl[2].node["inTime"] == "500", cl[2].node["inTime"])
    check("no repeat", q.cutToBeat(listOf(1, 2), edges, false, false, BeatHitLook.Zoom).layers.size == 3)
    // keyframes
    val k = sc(shape(1, 0, 1999, """<rotation><kf t="0" v="0"/><kf t="0.25" v="1" e="cubicBezier 0 0 0.5 1"/><kf t="1" v="4" e="linear"/></rotation><scale value="2,2"/>"""))
    val rev = k.layer(1)!!.withReversedKeyframes()
    val rk = rev.element(PropRef.Rotation)!!.keyframes; println(rk)
    check("reverse", rk.map { it.t } == listOf(0f, 0.75f, 1f) && rk.map { it.v } == listOf("4", "1", "0") && rk[2].e == "reverse cubicBezier 0 0 0.5 1")
    val un = k.layer(1)!!.at(500, 30).withoutKeyframes()
    check("removed", un.node.countKeyframes() == 0 && un.element(PropRef.Rotation)!!["value"]!!.toFloat().let { abs(it - 1f) < 0.05 }, un.element(PropRef.Rotation))
    // expression
    fun ev(t: String, x: Double = 1.5): List<Double> = Expression.parse(t).run(object : Expression.Inputs { override val time = x; override val variables = mapOf("index" to doubleArrayOf(3.0)); override val seed = 1; override fun valueAt(seconds: Double) = doubleArrayOf(seconds.coerceIn(0.0, 1.0) * 10, 5.0); override val firstKey = 0.0; override val lastKey = 1.0; override val fps = 30.0 }).toList()
    check("maths", ev("1+2*3-4/2") == listOf(5.0)); check("vector", ev("[1,2]*2+[1,1]") == listOf(3.0, 5.0)); check("value", ev("value+[0,time]") == listOf(10.0, 6.5))
    check("cond", ev("time>1 ? index : 0") == listOf(3.0)); check("vars", ev("var a = 2; var b = a*3\nb+Math.PI*0") == listOf(6.0))
    check("loop", ev("loopOut('cycle')") == listOf(5.0, 5.0)); check("pingpong", ev("loopOut(\"pingpong\")", 1.25) == listOf(7.5, 5.0), ev("loopOut(\"pingpong\")", 1.25)); check("offset", ev("loopOut('offset')") == listOf(15.0, 5.0), ev("loopOut('offset')"))
    check("continue", abs(ev("loopOut('continue')")[0] - 15.0) < 1e-6); check("linear", ev("linear(time,1,2,0,100)") == listOf(50.0)); check("wiggle", ev("wiggle(2,50)").let { it.size == 2 && it[0] != 10.0 && abs(it[0] - 10) <= 50 })
    for (t in listOf("", "1+", "foo", "foo(1)", "(1", "1 2", "loopOut('x')", "[1,2", "((((".repeat(40), "\"a")) check("refuses '${t.take(12)}'", try { ev(t); false } catch (e: Expression.Problem) { true })
    val ex = k.withExpression(1, Channel.Position, Expression.parse("[value[0]+time*100, value[1]]")); val ek = ex.layer(1)!!.element(PropRef.Location)!!.keyframes
    check("expression keys", ek.size == 2 && abs(floats(ek[1].v, floatArrayOf(0f))[0] - (100 + 196.6f)) < 0.3, ek)
    val rot = k.withExpression(1, Channel.Rotation, Expression.parse("90")).layer(1)!!.element(PropRef.Rotation)!!
    check("degrees", rot["value"] == "-90.000000" && !rot.isKeyframed, rot)
    val sr = k.withExpression(1, Channel.Scale, Expression.parse("50")).layer(1)!!.element(PropRef.Scale)!!; check("scale %", sr["value"] == "0.500000,0.500000", sr)
    // sound motion
    val curve = followSound(FloatArray(200) { if (it in 50..99) 1f else 0f }, Follow())
    check("follow", curve[40] == 0f && curve[95] > 0.95f && curve[110] in 0.2f..0.9f && curve[199] < 0.02f, listOf(curve[95], curve[110], curve[199]))
    val sm = k.withSoundMotion(1, PropRef.Scale, 0, 50f, 1, 0, curve).layer(1)!!
    fun at(l: Layer, ms: Int, ref: PropRef) = floats(l.element(ref)!!.valueAt(l.at(ms, 30).t), floatArrayOf(0f, 0f))
    check("sound scale", abs(at(sm, 950, PropRef.Scale)[0] - 3f) < 0.06 && abs(at(sm, 300, PropRef.Scale)[0] - 2f) < 0.01, at(sm, 950, PropRef.Scale).toList())
    check("bop", k.withBop(1, listOf(500), 0.2f, 200).layer(1)!!.let { abs(at(it, 500, PropRef.Scale)[0] - 2.4f) < 0.01 && abs(at(it, 1500, PropRef.Scale)[0] - 2f) < 0.01 })
    check("wiggle", k.withWiggle(1, Channel.Position, Wiggle(3f, floatArrayOf(40f, 20f, 0f))).layer(1)!!.element(PropRef.Location)!!.keyframes.size > 10)
    check("grid", bpmGrid(k.layer(1)!!, 120f, 100) == listOf(100, 600, 1100, 1600)); check("grid before", bpmGrid(k.layer(1)!!, 120f, 1100) == listOf(100, 600, 1100, 1600))
    // arrays
    val (g, ids) = k.withArray(1, ArrayPlan(false, 6, 3, 100f, 50f, 0f, false, 2, false), 0)
    println(g.layers.map { listOf(it.id, it.startTime, it.location.toList()) })
    check("grid array", g.layers.size == 6 && ids.size == 6 - 1 && g.layers.map { it.location.take(2) } == listOf(listOf(100f, 200f), listOf(200f, 200f), listOf(300f, 200f), listOf(100f, 250f), listOf(200f, 250f), listOf(300f, 250f)))
    val (li, _) = k.withArray(1, ArrayPlan(true, 4, 3, 0f, 0f, 100f, true, 3, true), 0)
    check("ring", li.layers[2].location.let { abs(it[0] - 100f) < 0.01 && abs(it[1] - 400f) < 0.01 }, li.layers[2].location.toList()); println(li.layers[1].node.toXml().take(900))
    val seq = sc(shape(1, 0, 999) + shape(2, 0, 499) + shape(3, 0, 999)).inSequence(listOf(1, 2, 3), 0); check("sequence", seq.layers.map { it.startTime } == listOf(0, 1000, 1500), seq.layers.map { it.startTime })
    // paste
    val from = k.layer(1)!!.at(500, 30).transformCopy(); val to = sc(shape(5, 0, 999)).layer(5)!!.at(0, 30)
    check("paste value", to.pasted(from, PropRef.Scale, PasteTiming.Value, false).element(PropRef.Scale)!!["value"] == "2,2"); val pr = to.pasted(from, PropRef.Rotation, PasteTiming.Keep, false).element(PropRef.Rotation)!!.keyframes
    check("paste keeps time", pr.map { it.t }.let { abs(it[1] - 0.5f) < 0.01 && abs(it[2] - 2f) < 0.01 }, pr)
    println(if (bad == 0) "ALL OK" else "$bad FAILED")
}
