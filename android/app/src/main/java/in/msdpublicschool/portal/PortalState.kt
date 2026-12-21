package `in`.msdpublicschool.portal

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

enum class Stage { Splash, SignIn, RoleSelect, Shell }
enum class ThemeMode { System, Light, Dark }

/**
 * Single observable state holder for the app (no extra lifecycle deps).
 * All server data comes from [api]; nothing here fabricates school data.
 */
class PortalState(context: Context) {
    val store = SessionStore(context.applicationContext)
    val api = ApiClient(store)

    var stage by mutableStateOf(Stage.Splash)
    var user by mutableStateOf<UserInfo?>(null)
    var roles by mutableStateOf<List<String>>(emptyList())
    var activeRole by mutableStateOf<String?>(null)

    var dashboard by mutableStateOf<Dashboard?>(null)
    /** Non-null when the shown dashboard is the offline cache (epoch millis fetched). */
    var dashboardCachedAt by mutableStateOf<Long?>(null)
    var dashboardError by mutableStateOf<String?>(null)
    var loadingDashboard by mutableStateOf(false)

    /** Selected child for guardian view (student_id); switching is atomic. */
    var selectedChildId by mutableStateOf<String?>(null)

    var signInNotice by mutableStateOf<String?>(null)

    // Appearance (kept from the demo slice).
    var themeMode by mutableStateOf(ThemeMode.System)
    var reduceMotion by mutableStateOf(false)
    var glassEnabled by mutableStateOf(true)

    val cacheOwner: String
        get() = "${user?.id ?: "anon"}|${activeRole ?: "none"}"

    val selectedChild: StudentBlock?
        get() {
            val children = dashboard?.children ?: return null
            return children.firstOrNull { it.studentId == selectedChildId } ?: children.firstOrNull()
        }

    /** Restore a stored session on launch; returns true if still signed in. */
    suspend fun restoreSession(): Boolean {
        if (!store.hasSession) return false
        return try {
            val me = api.get("/v1/me")
            val info = parseUser(me)
            val roleInfo = api.get("/v1/me/roles")
            user = info
            roles = roleInfo.strList("roles").ifEmpty { info.roles }
            activeRole = roleInfo.str("active_role") ?: info.activeRole
            store.userJson = Json.stringify(me)
            true
        } catch (e: SessionExpiredException) {
            signInNotice = "Your session has expired. Please sign in again."
            false
        } catch (e: Exception) {
            // Server unreachable: keep tokens so a later retry can succeed,
            // but do not pretend we are signed in.
            signInNotice = "Could not reach the school server to restore your session. " +
                "Check the server address below, then sign in."
            false
        }
    }

    suspend fun login(identifier: String, password: String) {
        val response = api.request(
            "POST", "/v1/auth/login",
            mapOf("identifier" to identifier.trim(), "password" to password),
            authenticated = false,
        )
        val access = response.str("access_token")
            ?: throw ApiException(0, "bad_response", "The server sent an unexpected response.")
        store.saveTokens(access, response.str("refresh_token"))
        val info = response.obj("user")?.let(::parseUser)
            ?: throw ApiException(0, "bad_response", "The server sent an unexpected response.")
        user = info
        roles = info.roles
        activeRole = info.activeRole
        store.userJson = Json.stringify(response.obj("user"))
        signInNotice = null
        dashboard = null
        dashboardCachedAt = null
        selectedChildId = null
    }

    /** Switch the server-side active role. Clears role-scoped cache + dashboard. */
    suspend fun switchRole(role: String) {
        if (role != activeRole) {
            val response = api.post("/v1/auth/switch-role", mapOf("role" to role))
            response.str("access_token")?.let { store.saveTokens(it, null) }
            roles = response.strList("roles").ifEmpty { roles }
            store.clearCache()
            dashboard = null
            dashboardCachedAt = null
            selectedChildId = null
        }
        activeRole = role
    }

    suspend fun loadDashboard() {
        loadingDashboard = true
        dashboardError = null
        try {
            val raw = api.requestRaw("GET", "/v1/dashboard")
            val parsed = parseDashboard(Json.parseObject(raw))
            dashboard = parsed
            dashboardCachedAt = null
            store.cacheDashboard(cacheOwner, raw)
            if (selectedChildId == null) {
                selectedChildId = parsed.children.firstOrNull()?.studentId
            }
        } catch (e: SessionExpiredException) {
            onSessionExpired()
        } catch (e: Exception) {
            val cached = store.cachedDashboard(cacheOwner)
            if (cached != null) {
                try {
                    dashboard = parseDashboard(Json.parseObject(cached.first))
                    dashboardCachedAt = cached.second
                    dashboardError = e.message
                } catch (parseError: Exception) {
                    dashboardError = e.message
                }
            } else {
                dashboardError = e.message ?: "Could not load your dashboard."
            }
        } finally {
            loadingDashboard = false
        }
    }

    suspend fun logout() {
        val refresh = store.refreshToken
        try {
            if (refresh != null) {
                api.request(
                    "POST", "/v1/auth/logout",
                    mapOf("refresh_token" to refresh), authenticated = false,
                )
            }
        } catch (e: Exception) {
            // Best effort: local session is cleared regardless.
        }
        clearLocalSession()
    }

    fun onSessionExpired() {
        clearLocalSession()
        signInNotice = "Your session has expired. Please sign in again."
        stage = Stage.SignIn
    }

    private fun clearLocalSession() {
        store.clearSession()
        user = null
        roles = emptyList()
        activeRole = null
        dashboard = null
        dashboardCachedAt = null
        dashboardError = null
        selectedChildId = null
    }
}
