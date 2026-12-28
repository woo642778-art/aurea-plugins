package app.absentmotion.aecompat

// Added 2026-12-28 (aurea-plugins editor, AE compatibility layer,
// patch 0036). AbsentMotion is Apache-2.0; LICENSE/NOTICE preserved.
//
// Native AE plug-in execution entry point: a Windows .aex (PE32+
// x86-64) binary is loaded by the C++ PE loader and its EffectMain
// runs in a pure x86-64 interpreter (shared/cpp/ae_hostemu/), driven
// through the PF_Cmd lifecycle. There is no matchName catalog
// substitution -- the guest binary itself executes; unknown imports
// and suites are reported in the probe JSON, not faked.
//
// iOS W^X: the interpreter never generates code and never maps
// writable+executable memory; guest bytes are read as data only, so
// no JIT entitlement is needed. (App Store policy on executing
// external code is a separate, non-technical risk.)
object AeNativePlugin {
    private val loaded: Boolean =
        runCatching { System.loadLibrary("aehostemu") }.isSuccess

    val isAvailable: Boolean get() = loaded

    /** True for a PE binary (MZ + PE signature) -- .aex/.dll shape. */
    fun isNativePlugin(bytes: ByteArray): Boolean {
        if (bytes.size < 0x40 || bytes[0] != 'M'.code.toByte() ||
            bytes[1] != 'Z'.code.toByte()
        ) return false
        val peOff = (bytes[0x3C].toInt() and 0xFF) or
            ((bytes[0x3D].toInt() and 0xFF) shl 8) or
            ((bytes[0x3E].toInt() and 0xFF) shl 16) or
            ((bytes[0x3F].toInt() and 0xFF) shl 24)
        return peOff + 4 <= bytes.size &&
            bytes[peOff] == 'P'.code.toByte() &&
            bytes[peOff + 1] == 'E'.code.toByte() &&
            bytes[peOff + 2] == 0.toByte() && bytes[peOff + 3] == 0.toByte()
    }

    /**
     * Import path entry: probe a plug-in file (load, ABOUT,
     * GLOBAL_SETUP, PARAMS_SETUP). Returns a JSON report string with
     * about text, parameters, missing imports/suites -- or
     * {"error": ...}. Blocking; call off the UI thread.
     */
    fun probe(bytes: ByteArray): String =
        if (loaded) nativeProbe(bytes)
        else """{"error":"aehostemu native library unavailable"}"""

    /**
     * Render float ARGB pixels (width*height*4) through the plug-in.
     * paramValues[i] sets parameter i (0 = input layer, ignored);
     * NaN keeps the plug-in default. Null on failure.
     */
    fun render(
        bytes: ByteArray,
        width: Int,
        height: Int,
        pixels: FloatArray,
        paramValues: DoubleArray? = null,
    ): FloatArray? =
        if (loaded) nativeRender(bytes, width, height, pixels, paramValues)
        else null

    private external fun nativeProbe(plugin: ByteArray): String

    private external fun nativeRender(
        plugin: ByteArray,
        width: Int,
        height: Int,
        pixels: FloatArray,
        paramValues: DoubleArray?,
    ): FloatArray?
}
