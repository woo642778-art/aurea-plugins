package app.absentmotion.plus
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.test.*
import androidx.compose.ui.unit.Density
import android.content.Desk
import app.absentmotion.desk.DeskApp
import app.absentmotion.desk.DeskAppState
import app.absentmotion.editor.*
import app.absentmotion.audio.*
import app.absentmotion.media.*
import app.absentmotion.model.*
import app.absentmotion.platform.Uri
import java.io.File
import javax.imageio.ImageIO
import kotlinx.coroutines.runBlocking
@OptIn(ExperimentalTestApi::class)
fun main(a: Array<String>) {
    Desk.context.getSharedPreferences("language", 0).edit().putString("tag", "ko").apply()

    val S = File(a[0]); val out = File(S, "uitest/ko").also { it.deleteRecursively(); it.mkdirs() }
    runSkikoComposeUiTest(size = Size(412 * 2f, 915 * 2f), density = Density(2f)) {
        val app = DeskAppState()
        val ctx = Desk.context
        fun uri(f: String) = Uri.parse(File(S, "media/$f").toURI().toString())
        val id = runBlocking {
            val song = audioDeclaration(ctx, uri("song.wav"), "audio/x-wav")!!; val clip = mediaDeclaration(ctx, uri("clip.mp4"), "video/mp4")!!; val photo = mediaDeclaration(ctx, uri("photo.png"), "image/png")!!
            var s = Scene.create("Plus test", 1080, 1920, 30, 0xFF202428.toInt())
            s = s.add(s.audioLayer(song, 0)!!, listOf(song)); s = s.add(s.videoLayer(clip, 0)!!, listOf(clip)); s = s.add(s.imageLayer(photo, 0, 4)!!, listOf(photo))
            s = s.add(Layer(XmlNode("text", linkedMapOf("id" to "500", "label" to "Caption", "startTime" to "0", "endTime" to "4000", "size" to "90", "align" to "center", "wrapWidth" to "900"), listOf(XmlNode("content", text = "one two three four"), XmlNode("fillColor", mapOf("value" to "#ffffffff"))))).withTransform("location", 540f, 960f, 0f))
            app.store.create(s.withBookmarks(listOf(500, 1000, 1500, 2000), true))
        }
        setContent { DeskApp(app) }
        val st = runBlocking { app.openNow(id)!! }
        waitUntil(timeoutMillis = 30_000) { app.engine.frame != null }
        mainClock.advanceTimeBy(1000)
        fun shot(name: String) { mainClock.advanceTimeBy(600); val n = onAllNodes(isRoot()).fetchSemanticsNodes().size; ImageIO.write(onAllNodes(isRoot())[n - 1].captureToImage().toAwtImage(), "png", File(out, "$name.png")) }
        shot("00-editor")
        val video = st.scene.layers.first { it.mediaFill?.video == true }.id
        st.selectedId = video
        shot("01-tools")
        Plus.show(); shot("02-menu")
        fun tool(id: Long, t: PlusTool, n: String) { st.selectedId = id; Plus.show(t); repeat(10) { Thread.sleep(100); mainClock.advanceTimeBy(100); waitForIdle() }; shot(n) }
        tool(video, PlusTool.Dance, "03-dance"); tool(video, PlusTool.Limb, "04-limb"); tool(video, PlusTool.Tempo, "05-tempo"); tool(video, PlusTool.Keys, "06-keys")
        Plus.close(); st.selectedId = null
    }
    runSkikoComposeUiTest(size = Size(412 * 2f, 915 * 2f), density = Density(2f)) {
        val settings = DeskAppState().settings
        InterfacePrefs.setTouches(Desk.context, true)
        setContent { PlusFrame { androidx.compose.runtime.CompositionLocalProvider(app.absentmotion.ui.editor.LocalWide provides false) { app.absentmotion.ui.home.SettingsPage(settings, {}, {}) } } }
        fun shot(name: String) { mainClock.advanceTimeBy(900); val n = onAllNodes(isRoot()).fetchSemanticsNodes().size; ImageIO.write(onAllNodes(isRoot())[n - 1].captureToImage().toAwtImage(), "png", File(out, "$name.png")) }
        shot("10-settings")
        onNodeWithText("설정 검색").performTextInput("미리보기"); shot("11-search")
        onNode(hasSetTextAction()).performTextClearance(); mainClock.advanceTimeBy(500)
        app.absentmotion.ui.home.HomeChrome.settingsSection = app.absentmotion.ui.home.SettingsSection.Customization; shot("12-custom")
        onNodeWithText("80%").performClick(); shot("13-small"); onNodeWithText("120%").performClick(); shot("14-big")
        onRoot().performTouchInput { down(0, Offset(200f, 500f)); down(1, Offset(500f, 900f)) }; shot("15-touch")
        InterfacePrefs.setTouches(Desk.context, false); InterfacePrefs.setSize(Desk.context, 100)
    }
    println("done"); Runtime.getRuntime().halt(0)
}
