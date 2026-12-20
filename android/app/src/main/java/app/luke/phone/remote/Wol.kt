package app.luke.phone.remote

import app.luke.phone.api.WolAdapter
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress

/**
 * Wake-on-LAN (2026-12-16): the magic packet (six 0xFF, then the PC's MAC sixteen times) sent to the LAN broadcast
 * address Luke reported, and to 255.255.255.255, on ports 9 and 7. It reaches the PC only from the same home network,
 * and only if its adapter and BIOS allow waking on it. Blocking: call from Dispatchers.IO. -> packets sent.
 */
object Wol {
    fun wake(adapters: List<WolAdapter>): Int {
        var sent = 0
        DatagramSocket().use { sock ->
            sock.broadcast = true
            for (a in adapters) {
                val mac = a.mac.split(':', '-').mapNotNull { it.toIntOrNull(16)?.toByte() }
                if (mac.size != 6) continue
                val data = ByteArray(6) { 0xFF.toByte() } + List(16) { mac }.flatten().toByteArray()
                for (host in listOf(a.broadcast, "255.255.255.255").filter { it.isNotBlank() }.distinct()) {
                    for (port in listOf(9, 7)) {
                        runCatching {
                            sock.send(DatagramPacket(data, data.size, InetAddress.getByName(host), port)); sent++
                        }
                    }
                }
            }
        }
        return sent
    }
}
