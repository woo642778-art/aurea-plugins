package app.absentmotion.plus
import kotlin.math.*
fun main() {
    var bad = 0
    fun ok(name: String, v: Boolean, more: Any? = "") { println((if (v) "ok   " else "FAIL ") + name + " " + (if (v) "" else more)); if (!v) bad++ }
    // physics: a pile of boxes comes to rest in the room, without sinking into each other
    val r = kotlin.random.Random(4)
    val bodies = List(12) { Body(200 + 60.0 * (it % 6), 100.0 + 130 * (it / 6), 40 + r.nextDouble() * 30, 25 + r.nextDouble() * 30, r.nextDouble()) }
    val room = Room(bodies, 1080.0, 1920.0, Fall(bounce = 0.3f))
    var t = System.nanoTime()
    repeat(8 * 240) { room.step(1.0 / 240) }
    println("ms " + (System.nanoTime() - t) / 1e6)
    ok("inside", bodies.all { b -> b.corners().all { it[0] > -6 && it[0] < 1086 && it[1] < 1926 } }, bodies.map { b -> b.corners().maxOf { it[1] } })
    ok("resting", bodies.all { hypot(it.vx, it.vy) < 25 }, bodies.map { hypot(it.vx, it.vy) })
    ok("on the floor or on others", bodies.maxOf { b -> b.corners().maxOf { it[1] } } > 1910)
    // no box sinks into another one by more than a few pixels
    fun deep(a: Body, b: Body): Double { var d = 1e9; val pa = a.corners(); val pb = b.corners()
        for (k in 0..3) { val t = if (k < 2) a.angle else b.angle; val x = if (k % 2 == 0) cos(t) else -sin(t); val y = if (k % 2 == 0) sin(t) else cos(t)
            d = min(d, min(pa.maxOf { it[0] * x + it[1] * y } - pb.minOf { it[0] * x + it[1] * y }, pb.maxOf { it[0] * x + it[1] * y } - pa.minOf { it[0] * x + it[1] * y })) }
        return d }
    val worst = bodies.indices.flatMap { i -> (i + 1 until bodies.size).map { deep(bodies[i], bodies[it]) } }.max()
    ok("apart", worst < 4, worst)
    // one box falls as g t^2 / 2 and bounces back lower
    val one = Body(500.0, 100.0, 50.0, 50.0, 0.0)
    val solo = Room(listOf(one), 1080.0, 1920.0, Fall(gravity = 1000f, bounce = 0.5f))
    repeat(240) { solo.step(1.0 / 240) }
    ok("free fall", abs(one.y - 600) < 3, one.y)
    var top = 1e9; var hit = false
    repeat(240 * 3) { solo.step(1.0 / 240); if (one.y > 1865) hit = true; if (hit) top = min(top, one.y) }
    ok("bounce height", abs(top - (1870 - 1770 * 0.25)) < 60, top)
    ok("no spin", abs(one.angle) < 1e-3, one.angle)
    // words
    ok("words", wordParts("a bc\n d", WordPart.Word) == listOf("a", "bc", "d"))
    ok("letters", wordParts("한글 👍🏽a", WordPart.Letter) == listOf("한", "글", "👍🏽", "a"), wordParts("한글 👍🏽a", WordPart.Letter))
    ok("hex", parseHex("#ff8000", 0x80112233.toInt()) == 0x80ff8000.toInt() && parseHex("f80", -1) == 0xffff8800.toInt() && parseHex("11223344", -1) == 0x44112233 && parseHex("zz", -1) == null)
    // tempo
    val beats = List(40) { 130.0 + it * 60000 / 128.0 + r.nextDouble() * 12 - 6 }.filterIndexed { i, _ -> i % 7 != 3 }
    ok("tempo", tempoOf(beats)!!.let { abs(it.first - 128) < 0.3 && abs(it.second - 130) < 12 }, tempoOf(beats))
    // cube: identity and a swapped table
    fun cube(n: Int, f: (Float, Float, Float) -> String) = "TITLE \"x\"\nLUT_3D_SIZE $n\n" + buildString { for (b in 0 until n) for (g in 0 until n) for (q in 0 until n) appendLine(f(q / (n - 1f), g / (n - 1f), b / (n - 1f))) }
    val id = parseCube(cube(17) { a, b, c -> "$a $b $c" }, "n")
    ok("cube identity", id.at(0.3f, 0.6f, 0.9f).let { abs(it[0] - .3f) < 1e-4 && abs(it[1] - .6f) < 1e-4 && abs(it[2] - .9f) < 1e-4 })
    ok("cube bad", runCatching { parseCube("hello", "n") }.exceptionOrNull() is BadTable)
    val one1 = parseCube("LUT_1D_SIZE 3\n0 0 0\n0.25 0.5 0.75\n1 1 1\n", "n")
    ok("cube 1d", one1.at(.5f, .5f, .5f).let { abs(it[0] - .25f) < 1e-3 && abs(it[2] - .75f) < 1e-3 })
    // the face to follow
    fun spot(x: Float, s: Float) = app.absentmotion.media.FaceSpot(x, 500f, s)
    val path = followFaces((0..20).toList(), (0..20).associateWith { if (it in 8..10) emptyList() else listOf(spot(300f + 5 * it, 200f), spot(900f, 120f)) })
    ok("follow", path.size == 18 && path.last().second[0] == 400f, path.map { it.second[0] })
    println(if (bad == 0) "ALL OK" else "$bad FAILED")
}
