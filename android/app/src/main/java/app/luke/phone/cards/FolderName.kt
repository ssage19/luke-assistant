package app.luke.phone.cards

/**
 * The name of a folder made from the phone (1.2.0, "New projects: browse and New Folder"): the same rules and the same
 * words as the server's `luke_newproj.name_problem`, so the field can say what is wrong while it is typed. The server
 * checks again; its 409 message is shown when it still refuses (a folder that already exists, say).
 */
object FolderName {
    const val MAX = 64
    private val BAD = Regex("[<>:\"/\\\\|?*\\u0000-\\u001f\\u007f]")
    private val RESERVED = setOf("con", "prn", "aux", "nul") + (1..9).map { "com$it" } + (1..9).map { "lpt$it" }

    /** "" when the name is fine, else one sentence saying why not. An empty field says nothing until [strict]. */
    fun problem(name: String, strict: Boolean = true): String {
        val n = name.trim()
        if (n.isEmpty()) return if (strict) "Give the folder a name." else ""
        if (n.length > MAX) return "That name is too long ($MAX characters at most)."
        if (BAD.containsMatchIn(n)) return "A folder name can't hold < > : \" / \\ | ? * ."
        if (n.first() in ".\$~-" || n.endsWith(".") || n.endsWith(" ")) return "A folder name can't start with . \$ ~ - or end with a dot or a space."
        if (n.substringBefore('.').lowercase() in RESERVED) return "Windows keeps that name for itself."
        return ""
    }

    fun ok(name: String): Boolean = problem(name) == ""
}
