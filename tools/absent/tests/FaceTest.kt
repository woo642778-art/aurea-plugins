package app.absentmotion.plus
import android.content.Desk
import app.absentmotion.desk.DeskAppState
import app.absentmotion.media.mediaDeclaration
import app.absentmotion.editor.*
import app.absentmotion.model.*
import app.absentmotion.platform.Uri
import java.io.File
import kotlinx.coroutines.*
object FaceT { @JvmStatic fun main(a: Array<String>) { val S = File(a[0]); val out = File(S, "uitest/out").also { it.mkdirs() }
    runBlocking {
        val app = DeskAppState(); val ctx = Desk.context
        val clip = mediaDeclaration(ctx, Uri.parse(File(S, "media/face.mp4").toURI().toString()), "video/mp4")!!
        var s = Scene.create("face", 1080, 1920, 30, 0xFF202428.toInt()); s = s.videoLayer(clip, 0).let { s.add(it!!, listOf(clip)) }
        val st = app.openNow(app.store.create(s))!!
        val v = st.scene.layers.first()
        val f = st.scene.findSubject(ctx, v) {}
        println("person ${f?.person} spots ${f?.spots?.size}")
        println(listOf(0, 30, 60, 90, 118).map { i -> i to f?.at(i)?.toList() })
        val fol = st.scene.withFollow(v.id, f!!, 1f, 0.3f)
        for (ms in listOf(0, 1000, 2000, 3000)) st.engine.stillPng(fol, ms, 540, 960, File(out, "face$ms.png"))
    }; System.exit(0) } }
