package `in`.msdpublicschool.portal

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * M6: Keystore-backed encryption for session secrets (access/refresh tokens
 * and the cached user profile). Platform APIs only — no new dependencies.
 *
 * A non-exportable AES-256 key lives in the Android Keystore under
 * [KEY_ALIAS]; each value is encrypted with AES-GCM using a fresh random IV
 * and stored in SharedPreferences as Base64(IV || ciphertext). The key never
 * leaves the Keystore, so copying the prefs file off the device does not
 * reveal the tokens. This protects data at rest on a lost/stolen device; it
 * does not protect against a compromised/rooted device while unlocked.
 */
object TokenCrypto {
    private const val TRANSFORMATION = "AES/GCM/NoPadding"
    private const val GCM_TAG_BITS = 128
    private const val IV_BYTES = 12

    /** Encrypts [plaintext]; returns Base64(IV || ciphertext+tag). */
    fun encrypt(key: SecretKey, plaintext: String): String {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, key)
        val iv = cipher.iv
        require(iv.size == IV_BYTES) { "Unexpected GCM IV length" }
        val ciphertext = cipher.doFinal(plaintext.toByteArray(Charsets.UTF_8))
        return Base64.getEncoder().encodeToString(iv + ciphertext)
    }

    /** Decrypts a blob from [encrypt]; null if malformed or tampered. */
    fun decrypt(key: SecretKey, blob: String?): String? {
        if (blob.isNullOrBlank()) return null
        return try {
            val raw = Base64.getDecoder().decode(blob)
            if (raw.size <= IV_BYTES) return null
            val iv = raw.copyOfRange(0, IV_BYTES)
            val ciphertext = raw.copyOfRange(IV_BYTES, raw.size)
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(GCM_TAG_BITS, iv))
            String(cipher.doFinal(ciphertext), Charsets.UTF_8)
        } catch (e: Exception) {
            // Tampered value, wrong/invalidated key, or corrupt prefs:
            // treat as "no stored secret" so the caller forces re-login.
            null
        }
    }
}

/** Provides the Android Keystore AES key, creating it on first use. */
object KeystoreKeyProvider {
    private const val KEY_ALIAS = "msd_portal_token_key"
    private const val ANDROID_KEYSTORE = "AndroidKeyStore"

    @Synchronized
    fun getOrCreate(): SecretKey? = try {
        val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
        (keyStore.getEntry(KEY_ALIAS, null) as? KeyStore.SecretKeyEntry)?.secretKey
            ?: run {
                val generator = KeyGenerator.getInstance(
                    KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE,
                )
                generator.init(
                    KeyGenParameterSpec.Builder(
                        KEY_ALIAS,
                        KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
                    )
                        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                        .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                        .setKeySize(256)
                        .setRandomizedEncryptionRequired(true)
                        .build(),
                )
                generator.generateKey()
            }
    } catch (e: Exception) {
        // Keystore unavailable (exotic device): caller must not fall back to
        // plaintext storage — session simply will not persist.
        null
    }
}
