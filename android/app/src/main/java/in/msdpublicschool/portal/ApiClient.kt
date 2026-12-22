package `in`.msdpublicschool.portal

import android.content.Context
import android.content.SharedPreferences
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** Server returned an error envelope (or an unparseable error body). */
class ApiException(
    val status: Int,
    val code: String,
    override val message: String,
    val fieldErrors: Map<String, Any?> = emptyMap(),
    val retryable: Boolean = false,
) : Exception(message) {
    /** Student ids the server says are still unmarked on submit (422). */
    val unmarkedStudentIds: List<String>
        get() = (fieldErrors["unmarked_student_ids"] as? List<*>)
            ?.mapNotNull { it as? String } ?: emptyList()
    /** Student ids the server says still need marks on submit-review (422). */
    val missingStudentIds: List<String>
        get() = (fieldErrors["missing_student_ids"] as? List<*>)
            ?.mapNotNull { it as? String } ?: emptyList()
}

/** The server could not be reached at all (offline, wrong base URL, timeout). */
class NetworkException(override val message: String, cause: Throwable? = null) :
    Exception(message, cause)

/** Refresh failed / session revoked: the user must sign in again. */
class SessionExpiredException : Exception("Your session has expired. Please sign in again.")

/**
 * Local storage for base URL, tokens and the offline cache.
 *
 * M6 hardening: access/refresh tokens and the cached user profile are
 * encrypted with an Android Keystore AES-256-GCM key (see SecureStore.kt);
 * only ciphertext is kept in SharedPreferences. Upgrading from M5 or
 * earlier deletes the old plaintext tokens and forces a fresh sign-in.
 * If the Keystore is unavailable the session is not persisted at all —
 * there is deliberately no plaintext fallback.
 * The offline cache holds only the last dashboard/notices/academics/fees
 * payloads for the signed-in user+role and is cleared on logout and role
 * switch; cache payloads themselves are not encrypted (documented gap).
 */
class SessionStore(context: Context) {
    private val prefs: SharedPreferences =
        context.getSharedPreferences("msd_portal_session", Context.MODE_PRIVATE)

    init {
        migratePlaintextSecrets()
    }

    /**
     * M5 and earlier stored tokens/profile in plaintext. On first M6 launch
     * remove them (and the offline cache) so the user signs in again and
     * only encrypted values are ever written from now on.
     */
    private fun migratePlaintextSecrets() {
        val legacyKeys = listOf(KEY_ACCESS, KEY_REFRESH, KEY_USER)
        if (legacyKeys.any { prefs.contains(it) }) {
            val editor = prefs.edit()
            legacyKeys.forEach { editor.remove(it) }
            removeCacheKeys(editor).apply()
        }
    }

    private fun encryptOrNull(plaintext: String?): String? {
        if (plaintext == null) return null
        val key = KeystoreKeyProvider.getOrCreate() ?: return null
        return try {
            TokenCrypto.encrypt(key, plaintext)
        } catch (e: Exception) {
            null
        }
    }

    private fun decryptOrNull(blob: String?): String? {
        if (blob == null) return null
        val key = KeystoreKeyProvider.getOrCreate() ?: return null
        return TokenCrypto.decrypt(key, blob)
    }

    var baseUrl: String
        get() = prefs.getString(KEY_BASE_URL, DEFAULT_BASE_URL) ?: DEFAULT_BASE_URL
        set(value) = prefs.edit().putString(KEY_BASE_URL, normaliseBaseUrl(value)).apply()

    val accessToken: String?
        get() = decryptOrNull(prefs.getString(KEY_ACCESS_ENC, null))

    val refreshToken: String?
        get() = decryptOrNull(prefs.getString(KEY_REFRESH_ENC, null))

    var userJson: String?
        get() = decryptOrNull(prefs.getString(KEY_USER_ENC, null))
        set(value) {
            val editor = prefs.edit()
            if (value == null) editor.remove(KEY_USER_ENC)
            else encryptOrNull(value)?.let { editor.putString(KEY_USER_ENC, it) }
                ?: editor.remove(KEY_USER_ENC)
            editor.apply()
        }

    fun saveTokens(access: String?, refresh: String?) {
        val editor = prefs.edit()
        if (access != null) {
            encryptOrNull(access)?.let { editor.putString(KEY_ACCESS_ENC, it) }
                ?: editor.remove(KEY_ACCESS_ENC)
        }
        if (refresh != null) {
            encryptOrNull(refresh)?.let { editor.putString(KEY_REFRESH_ENC, it) }
                ?: editor.remove(KEY_REFRESH_ENC)
        }
        editor.apply()
    }

    val hasSession: Boolean get() = !accessToken.isNullOrBlank() || !refreshToken.isNullOrBlank()

    /** Clears tokens, cached user and offline cache. Keeps the base URL setting. */
    fun clearSession() {
        val editor = prefs.edit()
            .remove(KEY_ACCESS_ENC).remove(KEY_REFRESH_ENC).remove(KEY_USER_ENC)
            .remove(KEY_ACCESS).remove(KEY_REFRESH).remove(KEY_USER)
        removeCacheKeys(editor).apply()
    }

    fun clearCache() {
        removeCacheKeys(prefs.edit()).apply()
    }

    /**
     * Removes every cache entry, including keyed payloads
     * (cache_academics_<key> / cache_academics_at_<key>, which carry the M4
     * academics and M5 fees payloads), so logout / role switch never leaves
     * one user+role's saved data behind for the next.
     */
    private fun removeCacheKeys(
        editor: SharedPreferences.Editor,
    ): SharedPreferences.Editor {
        for (key in prefs.all.keys) {
            if (key == KEY_CACHE_OWNER || key.startsWith("cache_")) editor.remove(key)
        }
        return editor
    }

    // Offline cache: raw JSON + fetch timestamp + owner (userId|role) so one
    // user's cached data is never shown to another.
    fun cacheDashboard(owner: String, rawJson: String) {
        prefs.edit()
            .putString(KEY_CACHE_OWNER, owner)
            .putString(KEY_CACHE_DASHBOARD, rawJson)
            .putLong(KEY_CACHE_DASHBOARD_AT, System.currentTimeMillis())
            .apply()
    }

    fun cachedDashboard(owner: String): Pair<String, Long>? {
        if (prefs.getString(KEY_CACHE_OWNER, null) != owner) return null
        val raw = prefs.getString(KEY_CACHE_DASHBOARD, null) ?: return null
        return raw to prefs.getLong(KEY_CACHE_DASHBOARD_AT, 0L)
    }

    fun cacheNotices(owner: String, rawJson: String) {
        prefs.edit()
            .putString(KEY_CACHE_OWNER, owner)
            .putString(KEY_CACHE_NOTICES, rawJson)
            .putLong(KEY_CACHE_NOTICES_AT, System.currentTimeMillis())
            .apply()
    }

    fun cachedNotices(owner: String): Pair<String, Long>? {
        if (prefs.getString(KEY_CACHE_OWNER, null) != owner) return null
        val raw = prefs.getString(KEY_CACHE_NOTICES, null) ?: return null
        return raw to prefs.getLong(KEY_CACHE_NOTICES_AT, 0L)
    }

    /** Generic keyed offline cache (M4 academics / M5 fees payloads), owner-scoped. */
    fun cachePayload(owner: String, key: String, rawJson: String) {
        prefs.edit().putString(KEY_CACHE_OWNER, owner)
            .putString(KEY_CACHE_ACADEMICS + "_" + key, rawJson)
            .putLong(KEY_CACHE_ACADEMICS_AT + "_" + key, System.currentTimeMillis()).apply()
    }

    fun cachedPayload(owner: String, key: String): Pair<String, Long>? {
        if (prefs.getString(KEY_CACHE_OWNER, null) != owner) return null
        val raw = prefs.getString(KEY_CACHE_ACADEMICS + "_" + key, null) ?: return null
        return raw to prefs.getLong(KEY_CACHE_ACADEMICS_AT + "_" + key, 0L)
    }

    companion object {
        /** Emulator -> host machine. Physical device: use the laptop's LAN IP. */
        const val DEFAULT_BASE_URL = "https://msd-portal-api.onrender.com"
        private const val KEY_BASE_URL = "base_url"
        // Legacy plaintext keys (M5 and earlier): deleted on M6 upgrade.
        private const val KEY_ACCESS = "access_token"
        private const val KEY_REFRESH = "refresh_token"
        private const val KEY_USER = "user_json"
        // M6 Keystore-encrypted values (Base64 IV||ciphertext).
        private const val KEY_ACCESS_ENC = "enc_access_token"
        private const val KEY_REFRESH_ENC = "enc_refresh_token"
        private const val KEY_USER_ENC = "enc_user_json"
        private const val KEY_CACHE_OWNER = "cache_owner"
        private const val KEY_CACHE_DASHBOARD = "cache_dashboard"
        private const val KEY_CACHE_DASHBOARD_AT = "cache_dashboard_at"
        private const val KEY_CACHE_NOTICES = "cache_notices"
        private const val KEY_CACHE_NOTICES_AT = "cache_notices_at"
        private const val KEY_CACHE_ACADEMICS = "cache_academics"
        private const val KEY_CACHE_ACADEMICS_AT = "cache_academics_at"

        fun normaliseBaseUrl(raw: String): String {
            var url = raw.trim().trimEnd('/')
            if (url.isNotEmpty() && !url.startsWith("http://") && !url.startsWith("https://")) {
                url = "http://$url"
            }
            return url.ifBlank { DEFAULT_BASE_URL }
        }
    }
}

/**
 * HTTP client for the M2/M3 API using HttpURLConnection (no extra deps).
 * All calls are suspend functions doing IO on Dispatchers.IO.
 * On 401 (authenticated call) it attempts one refresh-token rotation and
 * retries once; if that fails it clears the session and throws
 * [SessionExpiredException].
 */
class ApiClient(private val store: SessionStore) {

    private val refreshLock = Any()

    /** GET/POST/etc returning the raw response body (for cacheable payloads). */
    suspend fun requestRaw(
        method: String,
        path: String,
        body: Map<String, Any?>? = null,
        authenticated: Boolean = true,
    ): String = withContext(Dispatchers.IO) {
        try {
            execute(method, path, body, authenticated)
        } catch (e: ApiException) {
            if (e.status == 401 && authenticated && tryRefresh()) {
                try {
                    execute(method, path, body, authenticated)
                } catch (retry: ApiException) {
                    if (retry.status == 401) throw expireSession() else throw retry
                }
            } else if (e.status == 401 && authenticated) {
                throw expireSession()
            } else {
                throw e
            }
        }
    }

    suspend fun request(
        method: String,
        path: String,
        body: Map<String, Any?>? = null,
        authenticated: Boolean = true,
    ): Map<String, Any?> {
        val raw = requestRaw(method, path, body, authenticated)
        if (raw.isBlank()) return emptyMap()
        return try {
            Json.parseObject(raw)
        } catch (e: Exception) {
            throw ApiException(0, "bad_response", "The server sent an unexpected response.")
        }
    }

    suspend fun get(path: String): Map<String, Any?> = request("GET", path)
    suspend fun post(path: String, body: Map<String, Any?>? = null): Map<String, Any?> =
        request("POST", path, body)
    suspend fun put(path: String, body: Map<String, Any?>): Map<String, Any?> =
        request("PUT", path, body)

    private fun expireSession(): SessionExpiredException {
        store.clearSession()
        return SessionExpiredException()
    }

    /** One refresh attempt, serialised so parallel 401s rotate only once. */
    private fun tryRefresh(): Boolean {
        synchronized(refreshLock) {
            val refresh = store.refreshToken ?: return false
            return try {
                val raw = execute(
                    "POST", "/v1/auth/refresh",
                    mapOf("refresh_token" to refresh), authenticated = false,
                )
                val obj = Json.parseObject(raw)
                val access = obj.str("access_token") ?: return false
                store.saveTokens(access, obj.str("refresh_token"))
                true
            } catch (e: Exception) {
                false
            }
        }
    }

    private fun execute(
        method: String,
        path: String,
        body: Map<String, Any?>?,
        authenticated: Boolean,
    ): String {
        val url = URL(store.baseUrl + path)
        var connection: HttpURLConnection? = null
        try {
            connection = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = method
                connectTimeout = 10_000
                readTimeout = 15_000
                setRequestProperty("Accept", "application/json")
                if (authenticated) {
                    store.accessToken?.let { setRequestProperty("Authorization", "Bearer $it") }
                }
                if (body != null) {
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json")
                }
            }
            if (body != null) {
                connection.outputStream.use { it.write(Json.stringify(body).toByteArray(Charsets.UTF_8)) }
            }
            val status = connection.responseCode
            val stream = if (status in 200..299) connection.inputStream else connection.errorStream
            val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            if (status in 200..299) return text
            throw parseError(status, text)
        } catch (e: ApiException) {
            throw e
        } catch (e: IOException) {
            throw NetworkException(
                "Could not reach the school server at ${store.baseUrl}. " +
                    "Check the server is running and the server address is correct.",
                e,
            )
        } finally {
            connection?.disconnect()
        }
    }

    private fun parseError(status: Int, text: String): ApiException {
        val error = try {
            Json.parseObject(text).obj("error")
        } catch (e: Exception) {
            null
        }
        if (error == null) {
            return ApiException(status, "http_$status", "Request failed (HTTP $status).")
        }
        return ApiException(
            status = status,
            code = error.strOr("code", "error"),
            message = error.strOr("message", "Request failed (HTTP $status)."),
            fieldErrors = error.obj("field_errors") ?: emptyMap(),
            retryable = error.bool("retryable"),
        )
    }

    companion object {
        fun query(params: Map<String, String>): String =
            if (params.isEmpty()) "" else params.entries.joinToString("&", prefix = "?") {
                "${URLEncoder.encode(it.key, "UTF-8")}=${URLEncoder.encode(it.value, "UTF-8")}"
            }
    }
}
