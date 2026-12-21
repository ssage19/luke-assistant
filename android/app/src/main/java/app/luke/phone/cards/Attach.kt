package app.luke.phone.cards

/**
 * Files sent into a session from the phone (1.2.1): which kinds the picker offers, which form a virtual document
 * (a Google Doc, Sheet or Slides in Drive) is exported as, the name it is sent under, and the 12 MB cap. Pure Kotlin,
 * so the choices can be tested without a phone. The server checks the kind again and answers 415 for anything else.
 */
object Attach {
    const val MAX_BYTES = 12 * 1024 * 1024
    const val TOO_BIG = "That file is larger than 12 MB."

    const val DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    const val XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    const val PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

    /** What the system picker may show (Google Drive and other cloud providers list their files under these too). */
    val PICKER_TYPES = arrayOf(
        "image/*", "application/pdf", "text/*", "application/json", "text/csv",
        DOCX, XLSX, PPTX, "application/zip",
    )

    private val EXT = mapOf(
        "image/jpeg" to "jpg", "image/png" to "png", "image/gif" to "gif", "image/webp" to "webp",
        "application/pdf" to "pdf", "text/plain" to "txt", "text/markdown" to "md", "text/csv" to "csv",
        "text/comma-separated-values" to "csv", "application/json" to "json", "text/html" to "html",
        DOCX to "docx", XLSX to "xlsx", PPTX to "pptx", "application/zip" to "zip",
    )

    /** The OOXML form of a Google-native document, by the document's own type. */
    private val OOXML_FOR = mapOf(
        "application/vnd.google-apps.document" to DOCX,
        "application/vnd.google-apps.spreadsheet" to XLSX,
        "application/vnd.google-apps.presentation" to PPTX,
    )

    /** The file extension for [mime] (without the dot), or "" when it is not one Luke knows. */
    fun extensionFor(mime: String?): String {
        val m = mime?.substringBefore(';')?.trim()?.lowercase() ?: return ""
        return EXT[m] ?: ""
    }

    /**
     * The type to export a virtual document as, from the types it can be streamed as ([streamTypes], what
     * `ContentResolver.getStreamTypes` gives for any type): PDF first, then the OOXML type that matches [sourceMime]
     * (or any OOXML type when the source is not known), then plain text. Null when none of those is offered.
     */
    fun exportType(streamTypes: List<String>, sourceMime: String? = null): String? {
        val have = streamTypes.map { it.substringBefore(';').trim().lowercase() }.toSet()
        if ("application/pdf" in have) return "application/pdf"
        val match = OOXML_FOR[sourceMime?.lowercase()]
        if (match != null && match in have) return match
        if (match == null) listOf(DOCX, XLSX, PPTX).firstOrNull { it in have }?.let { return it }
        if ("text/plain" in have) return "text/plain"
        return null
    }

    /**
     * The name to send under: the document's display name (never a provider's id), with the extension of [mime] added
     * when the name does not already end in it (a Google Doc exported as PDF: "Plan" → "Plan.pdf"). A file sent as it
     * is ([exported] false) keeps an extension it already has ("photo.jpeg" stays). Folders and characters a file name
     * cannot hold are taken out; an empty name becomes "file".
     */
    fun uploadName(displayName: String?, mime: String?, exported: Boolean = false): String {
        var n = (displayName ?: "").substringAfterLast('/').substringAfterLast('\\')
            .replace(Regex("[\\u0000-\\u001f\\u007f<>:\"|?*]"), "").trim().trim('.')
        if (n.isEmpty()) n = "file"
        if (n.length > 110) n = n.substring(0, 100) + n.substring(n.length - 10)    // keep the end: its extension
        val ext = extensionFor(mime)
        val hasOwn = Regex("\\.[A-Za-z0-9]{1,5}$").containsMatchIn(n)
        if (ext.isNotEmpty() && !n.lowercase().endsWith(".$ext") && (exported || !hasOwn)) {
            // "Report.docx" exported as PDF becomes "Report.pdf", not "Report.docx.pdf"
            val stem = n.substringBeforeLast('.', n)
            val oldExt = n.substringAfterLast('.', "").lowercase()
            n = (if (oldExt.isNotEmpty() && oldExt in EXT.values) stem else n) + ".$ext"
        }
        return n.take(120)
    }

    /** True when [size] bytes (a known size, or what was read) is over the cap. A negative size is unknown: not over. */
    fun tooBig(size: Long): Boolean = size > MAX_BYTES
}
