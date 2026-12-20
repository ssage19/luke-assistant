package app.luke.phone.send

import app.luke.phone.api.ApiException
import app.luke.phone.api.Prepared
import app.luke.phone.api.Project
import app.luke.phone.api.SendResult

/** The two calls a send needs. [app.luke.phone.api.LukeApi] provides both. */
interface SendApi {
    fun prepareSend(projectId: String, askId: String, text: String): Prepared
    fun send(p: Prepared): SendResult
}

/**
 * The confirm-before-send rule, kept apart from the UI so it can be tested.
 *
 *  1. A message to a session is always two server calls: `prepare` (the server names the target and fixes the text)
 *     and `send` (with the single-use confirmation id).
 *  2. Between them the user sees the target project and the exact text, and must tap SEND ([confirm]).
 *  3. What is sent is the prepared text, never the text field: editing after review discards the confirmation.
 *  4. A permission wait is never answerable; nothing is sent on a notification action; a confirmation is used once.
 */
class SendFlow(private val api: SendApi, private val now: () -> Long = System::currentTimeMillis) {

    sealed class State {
        data object Idle : State()
        data class Draft(val project: Project, val question: String, val text: String) : State()
        data class Preparing(val project: Project, val question: String, val text: String) : State()
        data class Confirm(val project: Project, val question: String, val prepared: Prepared, val until: Long) : State()
        data class Sending(val prepared: Prepared) : State()
        data class Sent(val name: String, val text: String) : State()
        data class Failed(val project: Project?, val question: String, val text: String, val message: String) : State()
    }

    var state: State = State.Idle
        private set

    /** Open the answer screen for one question of a project. Refused for permission waits and unsendable rows. */
    fun start(project: Project, question: String, text: String = ""): Boolean {
        if (!project.answerable) {
            state = State.Failed(project, question, text,
                project.sendNote.ifBlank {
                    if (project.wait == "permission") "It is waiting for permission. Allow it at the PC."
                    else "This one has to be answered at the PC."
                })
            return false
        }
        state = State.Draft(project, question, text)
        return true
    }

    fun edit(text: String) {
        when (val s = state) {
            is State.Draft -> state = s.copy(text = text)
            is State.Confirm -> state = State.Draft(s.project, s.question, text)   // the confirmation is dropped
            is State.Failed -> if (s.project != null) state = State.Draft(s.project, s.question, text)
            else -> {}
        }
    }

    /** Back from the confirm view to editing; the confirmation id is forgotten. */
    fun back() {
        val s = state
        if (s is State.Confirm) state = State.Draft(s.project, s.question, s.prepared.text)
    }

    fun cancel() { state = State.Idle }

    /** Step one. Blocking (call off the main thread). */
    fun prepare() {
        val s = state as? State.Draft ?: return
        if (s.text.isBlank()) { state = State.Failed(s.project, s.question, s.text, "There is nothing to send."); return }
        state = State.Preparing(s.project, s.question, s.text)
        state = try {
            val p = api.prepareSend(s.project.id, s.project.askId, s.text)
            if (p.target.projectId != s.project.id) {
                State.Failed(s.project, s.question, s.text, "Luke named a different project. Nothing was sent.")
            } else {
                State.Confirm(s.project, p.target.question.ifBlank { s.question }, p, now() + (p.expiresIn.coerceIn(5, 600) - 3) * 1000L)
            }
        } catch (e: ApiException) {
            State.Failed(s.project, s.question, s.text, e.message)
        } catch (e: Exception) {
            State.Failed(s.project, s.question, s.text, "Could not reach Luke: ${e.message ?: e.javaClass.simpleName}")
        }
    }

    /**
     * Step two, only from the SEND button of the confirm view. [shownText] is the text that view displayed; it must be
     * the prepared text, or nothing is sent. Blocking.
     */
    fun confirm(shownText: String): Boolean {
        val s = state as? State.Confirm ?: return false
        if (shownText != s.prepared.text) {
            state = State.Failed(s.project, s.question, s.prepared.text, "The text on screen is not what was reviewed. Nothing was sent.")
            return false
        }
        if (now() > s.until) {
            state = State.Failed(s.project, s.question, s.prepared.text, "The confirmation ran out. Review it again.")
            return false
        }
        state = State.Sending(s.prepared)      // the id is used once, whatever happens next
        return try {
            val r = api.send(s.prepared)
            state = if (r.ok) State.Sent(r.name.ifBlank { s.prepared.target.name }, s.prepared.text)
            else State.Failed(s.project, s.question, s.prepared.text, "Luke did not send it.")
            r.ok
        } catch (e: ApiException) {
            state = State.Failed(s.project, s.question, s.prepared.text, e.message); false
        } catch (e: Exception) {
            state = State.Failed(s.project, s.question, s.prepared.text,
                "Could not reach Luke; it may or may not have been sent. Check the board. (${e.message ?: e.javaClass.simpleName})")
            false
        }
    }
}
