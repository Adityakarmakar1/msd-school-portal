package `in`.msdpublicschool.portal

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

/**
 * M6: AES-GCM token encryption round-trip. Uses a software key on the JVM;
 * on device the same TokenCrypto code runs with the Android Keystore key.
 */
class TokenCryptoTest {

    private fun softwareKey(): SecretKey =
        KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()

    @Test
    fun encryptDecryptRoundTrip() {
        val key = softwareKey()
        val token = "eyJhbGciOiJIUzI1NiJ9.synthetic-test-token.signature"
        val blob = TokenCrypto.encrypt(key, token)
        assertNotEquals(token, blob)
        assertEquals(token, TokenCrypto.decrypt(key, blob))
    }

    @Test
    fun freshIvPerEncryption() {
        val key = softwareKey()
        val a = TokenCrypto.encrypt(key, "same-token")
        val b = TokenCrypto.encrypt(key, "same-token")
        assertNotEquals(a, b)
        assertEquals("same-token", TokenCrypto.decrypt(key, a))
        assertEquals("same-token", TokenCrypto.decrypt(key, b))
    }

    @Test
    fun tamperedBlobDecryptsToNull() {
        val key = softwareKey()
        val blob = TokenCrypto.encrypt(key, "secret-token")
        val raw = java.util.Base64.getDecoder().decode(blob)
        raw[raw.lastIndex] = (raw[raw.lastIndex].toInt() xor 1).toByte()
        val tampered = java.util.Base64.getEncoder().encodeToString(raw)
        assertNull(TokenCrypto.decrypt(key, tampered))
    }

    @Test
    fun wrongKeyAndGarbageDecryptToNull() {
        val blob = TokenCrypto.encrypt(softwareKey(), "secret-token")
        assertNull(TokenCrypto.decrypt(softwareKey(), blob))
        assertNull(TokenCrypto.decrypt(softwareKey(), "not-base64!!"))
        assertNull(TokenCrypto.decrypt(softwareKey(), ""))
        assertNull(TokenCrypto.decrypt(softwareKey(), null))
    }
}
