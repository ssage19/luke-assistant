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

    /**
     * The line said after a folder was made (1.2.1): "Made Wren Mill and a private GitHub repo." when [githubUrl] is set,
     * then the server's [note] and [githubNote] (the repo name used, or why GitHub refused) as they come.
     */
    fun madeLine(name: String, git: Boolean, note: String = "", githubUrl: String = "", githubNote: String = ""): String {
        val head = when {
            githubUrl.isNotBlank() -> "Made $name and a private GitHub repo."
            git -> "Made $name, with a git repository."
            else -> "Made $name."
        }
        return listOf(head, note.trim(), githubNote.trim()).filter { it.isNotEmpty() }.joinToString(" ")
    }

    /** The GitHub switch under "Start a git repository" (1.2.1): null = hide it (an older server). */
    data class GithubSwitch(val enabled: Boolean, val on: Boolean, val footnote: String)

    fun githubSwitch(ready: Boolean?, user: String, why: String, git: Boolean, want: Boolean): GithubSwitch? = when {
        ready == null -> null
        !ready -> GithubSwitch(false, false, why.ifBlank { "GitHub isn't set up on the PC." })
        !git -> GithubSwitch(false, false, "Needs a git repository.")
        else -> GithubSwitch(true, want, if (user.isNotBlank()) "As $user on GitHub." else "On GitHub.")
    }
}
