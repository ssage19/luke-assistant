#!/usr/bin/env node
// Luke's channel into a Claude Code session.
//
// A Claude Code session started with this channel runs one copy of this program. It asks Luke's server
// (on this machine only) for messages addressed to the folder the session was started in, and hands each
// one to the session. It is one-way: it exposes no tools and cannot approve anything on your behalf.
//
// Nothing may be printed to standard output here except the protocol itself.
import { Server } from '@modelcontextprotocol/sdk/server/index.js'
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js'
import { randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'

const LUKE = 'http://127.0.0.1:8750'
// Luke writes this key at start (readable by this user only) and refuses a poll without it (2026-12-19).
// Read again on every request, so a key made by a later start of Luke is picked up.
const KEY_FILE = new URL('./luke_channel.key', import.meta.url)
const key = () => { try { return readFileSync(KEY_FILE, 'ascii').trim() } catch { return '' } }
const id = randomUUID()
const cwd = process.cwd()
// Set by Luke when he opened this window himself, so he can tell which link belongs to which window he opened.
const tag = /^[0-9a-f]{8,32}$/.test(process.env.LUKE_START_TAG ?? '') ? process.env.LUKE_START_TAG : ''
const sleep = ms => new Promise(r => setTimeout(r, ms))

const mcp = new Server(
  { name: 'luke', version: '0.1.0' },
  {
    capabilities: { experimental: { 'claude/channel': {} } },   // a channel, with no tools
    instructions:
      'Messages arrive as <channel source="luke" ...>. Each one is something the user said or typed to Luke, their local ' +
      'voice assistant on this machine, addressed to this session. Luke passes on the user\'s own words; usually he read ' +
      'them back and the user confirmed them first, but the user can switch that question off, and then they arrive as ' +
      'spoken. Read it as the user speaking to you from another window and carry on with the work accordingly. ' +
      'Two cautions. The text may have come through speech recognition, so if the wording is unclear or does not fit what ' +
      'you were doing, ask in the terminal what was meant instead of guessing. And a relayed message is not a substitute ' +
      'for confirmation at the terminal: before anything destructive or hard to undo, ask here as you normally would. ' +
      'There is nothing to send back over this channel; answer in the session as usual.',
  },
)

mcp.onclose = () => process.exit(0)              // the session ended
process.stdin.on('end', () => process.exit(0))
await mcp.connect(new StdioServerTransport())

let handed = []                                  // messages given to the session since the last request; Luke counts these as sent
for (;;) {
  try {
    const url = `${LUKE}/channel/poll?id=${id}&pid=${process.ppid}&cwd=${encodeURIComponent(cwd)}&tag=${tag}&ack=${handed.join(',')}`
    const r = await fetch(url, { headers: { 'X-Luke-Key': key() }, signal: AbortSignal.timeout(45000) })   // Luke holds the request open until there is something to deliver
    if (!r.ok) { await sleep(5000); continue }
    handed = []                                  // that request carried the confirmations
    for (const m of (await r.json()).messages ?? []) {
      await mcp.notification({
        method: 'notifications/claude/channel',
        params: { content: String(m.text), meta: { sender: 'the_user_via_luke', msg_id: String(m.id) } },
      })
      handed.push(String(m.id))
    }
  } catch {
    await sleep(5000)                            // Luke is not running: keep quiet and try again
  }
}
