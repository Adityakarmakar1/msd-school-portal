package `in`.msdpublicschool.portal

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Assignment
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.automirrored.outlined.MenuBook
import androidx.compose.material.icons.outlined.AccountBalanceWallet
import androidx.compose.material.icons.outlined.CalendarMonth
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.automirrored.outlined.EventNote
import androidx.compose.material.icons.outlined.FamilyRestroom
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.MoreHoriz
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.SwapHoriz
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import `in`.msdpublicschool.portal.designsystem.MsdCard
import `in`.msdpublicschool.portal.designsystem.MsdChip
import `in`.msdpublicschool.portal.designsystem.MsdContextSelector
import `in`.msdpublicschool.portal.designsystem.MsdDemoBadge
import `in`.msdpublicschool.portal.designsystem.MsdField
import `in`.msdpublicschool.portal.designsystem.MsdGlassBottomNav
import `in`.msdpublicschool.portal.designsystem.MsdListRow
import `in`.msdpublicschool.portal.designsystem.MsdMetricCard
import `in`.msdpublicschool.portal.designsystem.MsdNavItem
import `in`.msdpublicschool.portal.designsystem.MsdPrimaryButton
import `in`.msdpublicschool.portal.designsystem.MsdRadius
import `in`.msdpublicschool.portal.designsystem.MsdSecondaryButton
import `in`.msdpublicschool.portal.designsystem.MsdSectionTitle
import `in`.msdpublicschool.portal.designsystem.MsdSpacing
import `in`.msdpublicschool.portal.designsystem.MsdTheme
import `in`.msdpublicschool.portal.designsystem.MsdThemeTokens
import `in`.msdpublicschool.portal.designsystem.PillTone
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

const val APP_VERSION = "0.6.0-m6"

@Composable
fun MsdApp() {
    val context = LocalContext.current
    val state = remember { PortalState(context) }
    val dark = when (state.themeMode) {
        ThemeMode.System -> isSystemInDarkTheme()
        ThemeMode.Light -> false
        ThemeMode.Dark -> true
    }
    MsdTheme(darkTheme = dark, reduceMotion = state.reduceMotion, glassEnabled = state.glassEnabled) {
        when (state.stage) {
            Stage.Splash -> SplashScreen(state)
            Stage.SignIn -> SignInScreen(state)
            Stage.RoleSelect -> RoleSelectScreen(state)
            Stage.Shell -> RoleShell(state)
        }
    }
}

@Composable
private fun SplashScreen(state: PortalState) {
    val colors = MsdThemeTokens.colors
    val reduce = MsdThemeTokens.reduceMotion
    LaunchedEffect(Unit) {
        val started = System.currentTimeMillis()
        val restored = state.restoreSession()
        val minShow = if (reduce) 500 else 1300
        val elapsed = System.currentTimeMillis() - started
        if (elapsed < minShow) delay(minShow - elapsed)
        state.stage = if (restored) Stage.RoleSelect else Stage.SignIn
    }
    Box(
        Modifier
            .fillMaxSize()
            .background(Brush.verticalGradient(listOf(colors.header, colors.headerDeep)))
            .statusBarsPadding()
            .padding(24.dp),
        contentAlignment = Alignment.Center,
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            SchoolLogoTile(116)
            Spacer(Modifier.height(24.dp))
            Text(
                "MSD Public School",
                style = MaterialTheme.typography.headlineMedium,
                color = colors.headerText, textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(6.dp))
            Text(
                "Student · Parent · Teacher portal",
                style = MaterialTheme.typography.bodyLarge,
                color = colors.headerMuted, textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(20.dp))
            MsdDemoBadge("M6 · SYNTHETIC DEMO DATA")
            Spacer(Modifier.height(16.dp))
            CircularProgressIndicator(color = colors.headerText, modifier = Modifier.size(28.dp))
        }
    }
}

@Composable
private fun SignInScreen(state: PortalState) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var identifier by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var showPassword by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var networkError by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var showAdvanced by remember { mutableStateOf(false) }
    var baseUrl by remember { mutableStateOf(state.store.baseUrl) }

    fun attemptLogin() {
        if (identifier.isBlank() || password.isBlank()) {
            error = "Enter your ID and password."
            networkError = false
            return
        }
        busy = true
        error = null
        networkError = false
        state.store.baseUrl = baseUrl
        baseUrl = state.store.baseUrl
        scope.launch {
            try {
                state.login(identifier, password)
                password = ""
                state.stage = Stage.RoleSelect
            } catch (e: ApiException) {
                error = if (e.status == 401) {
                    "Invalid ID or password. Please check and try again."
                } else {
                    e.message
                }
            } catch (e: NetworkException) {
                error = e.message
                networkError = true
                showAdvanced = true
            } catch (e: Exception) {
                error = e.message ?: "Sign-in failed. Please try again."
            } finally {
                busy = false
            }
        }
    }

    Column(
        Modifier.fillMaxSize().background(colors.background).verticalScroll(rememberScrollState()),
    ) {
        Box(
            Modifier
                .fillMaxWidth()
                .background(Brush.verticalGradient(listOf(colors.header, colors.headerDeep)))
                .statusBarsPadding()
                .padding(horizontal = 24.dp, vertical = 28.dp),
            contentAlignment = Alignment.Center,
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                SchoolLogoTile(88)
                Spacer(Modifier.height(14.dp))
                Text("MSD Public School", style = MaterialTheme.typography.titleLarge, color = colors.headerText)
                Text("School portal", style = MaterialTheme.typography.bodyMedium, color = colors.headerMuted)
            }
        }
        Column(Modifier.padding(horizontal = MsdSpacing.gutter, vertical = 24.dp)) {
            Text("Sign in", style = MaterialTheme.typography.headlineMedium, color = colors.textPrimary)
            Spacer(Modifier.height(6.dp))
            Text("Access your school account", style = MaterialTheme.typography.bodyLarge, color = colors.textSecondary)
            Spacer(Modifier.height(12.dp))
            MsdDemoBadge("M6 · SYNTHETIC DEMO DATA")
            Spacer(Modifier.height(8.dp))
            Text(
                "Sign-in is checked by the school server. Demo accounts use synthetic data only.",
                style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
            )
            if (state.signInNotice != null) {
                Spacer(Modifier.height(12.dp))
                MsdCard {
                    Text(state.signInNotice!!, style = MaterialTheme.typography.bodyMedium, color = colors.warningText)
                }
            }
            Spacer(Modifier.height(20.dp))
            MsdField(
                label = "Admission No. / Staff ID / Username",
                value = identifier,
                onValueChange = { identifier = it; error = null },
                placeholder = "e.g. student@demo.msd",
                leadingIcon = Icons.Outlined.Person,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
            )
            Spacer(Modifier.height(16.dp))
            MsdField(
                label = "Password",
                value = password,
                onValueChange = { password = it; error = null },
                placeholder = "Enter password",
                leadingIcon = Icons.Outlined.Lock,
                visualTransformation = if (showPassword) VisualTransformation.None else PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
                trailing = {
                    IconButton(onClick = { showPassword = !showPassword }) {
                        Icon(
                            if (showPassword) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility,
                            contentDescription = if (showPassword) "Hide password" else "Show password",
                            tint = colors.textSecondary,
                        )
                    }
                },
            )
            if (error != null) {
                Spacer(Modifier.height(12.dp))
                Text(error!!, style = MaterialTheme.typography.bodyMedium, color = colors.error)
                if (networkError) {
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "Hint: on the Android emulator the server address is " +
                            "http://10.0.2.2:8000. On a physical phone, use your laptop's " +
                            "Wi-Fi IP address (for example http://192.168.1.10:8000) with the " +
                            "backend running on the same Wi-Fi.",
                        style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                    )
                }
            }
            Spacer(Modifier.height(24.dp))
            MsdPrimaryButton(
                text = if (busy) "Signing in…" else "Sign in",
                enabled = !busy,
                onClick = ::attemptLogin,
            )
            Spacer(Modifier.height(8.dp))
            Box(
                Modifier.fillMaxWidth().heightIn(min = 48.dp)
                    .clickable { showAdvanced = !showAdvanced }
                    .semantics { contentDescription = "Server settings" },
                contentAlignment = Alignment.Center,
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.Settings, contentDescription = null, tint = colors.textSecondary, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(
                        if (showAdvanced) "Hide server settings" else "Server settings",
                        style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                    )
                }
            }
            if (showAdvanced) {
                MsdField(
                    label = "Server address",
                    value = baseUrl,
                    onValueChange = { baseUrl = it },
                    placeholder = SessionStore.DEFAULT_BASE_URL,
                    helper = "Emulator: http://10.0.2.2:8000 · Physical phone: laptop Wi-Fi IP, " +
                        "e.g. http://192.168.1.10:8000 (same Wi-Fi, backend on --host 0.0.0.0).",
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                )
                Spacer(Modifier.height(10.dp))
                MsdSecondaryButton("Save server address", onClick = {
                    state.store.baseUrl = baseUrl
                    baseUrl = state.store.baseUrl
                    error = null
                    networkError = false
                })
            }
            Spacer(Modifier.height(12.dp))
            Box(Modifier.fillMaxWidth().heightIn(min = 48.dp), contentAlignment = Alignment.Center) {
                Text(
                    "Forgot password? Contact the school office to reset your account.",
                    style = MaterialTheme.typography.bodySmall,
                    color = colors.textMuted, textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
private fun RoleSelectScreen(state: PortalState) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    var selected by remember(state.activeRole, state.roles) {
        mutableStateOf(state.activeRole?.takeIf { it in state.roles } ?: state.roles.firstOrNull())
    }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(
        Modifier.fillMaxSize().background(colors.background).statusBarsPadding()
            .verticalScroll(rememberScrollState()).padding(horizontal = MsdSpacing.gutter, vertical = 20.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            SchoolLogoTile(56)
            Spacer(Modifier.width(12.dp))
            Column {
                Text("MSD Public School", style = MaterialTheme.typography.titleMedium, color = colors.textPrimary)
                Text(
                    state.user?.let { "${it.displayName} · ${it.identifier}" } ?: "",
                    style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
                )
            }
        }
        Spacer(Modifier.height(28.dp))
        Text("Select your role", style = MaterialTheme.typography.headlineMedium, color = colors.textPrimary)
        Spacer(Modifier.height(6.dp))
        Text(
            "Only roles granted by the school to your account are shown.",
            style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
        )
        Spacer(Modifier.height(20.dp))
        if (state.roles.isEmpty()) {
            ErrorCard(
                "No role has been granted to this account yet. Please contact the school office.",
            )
        } else {
            state.roles.forEach { role ->
                RoleCard(
                    icon = roleIcon(role),
                    title = roleLabel(role),
                    subtitle = roleSubtitle(role),
                    selected = selected == role,
                ) { selected = role }
                Spacer(Modifier.height(12.dp))
            }
        }
        if (error != null) {
            Spacer(Modifier.height(4.dp))
            Text(error!!, style = MaterialTheme.typography.bodyMedium, color = colors.error)
            Spacer(Modifier.height(8.dp))
        }
        Spacer(Modifier.height(12.dp))
        MsdPrimaryButton(
            text = when {
                busy -> "Continuing…"
                selected != null -> "Continue as ${roleLabel(selected!!)}"
                else -> "Continue"
            },
            enabled = !busy && selected != null,
            onClick = {
                val role = selected ?: return@MsdPrimaryButton
                busy = true
                error = null
                scope.launch {
                    try {
                        state.switchRole(role)
                        state.stage = Stage.Shell
                        state.loadDashboard()
                    } catch (e: SessionExpiredException) {
                        state.onSessionExpired()
                    } catch (e: Exception) {
                        error = e.message ?: "Could not switch role. Please retry."
                    } finally {
                        busy = false
                    }
                }
            },
        )
        Spacer(Modifier.height(12.dp))
        MsdSecondaryButton("Sign out", onClick = {
            scope.launch {
                state.logout()
                state.stage = Stage.SignIn
            }
        })
        Spacer(Modifier.height(12.dp))
        MsdDemoBadge("M6 · SYNTHETIC DEMO DATA")
    }
}

private fun roleIcon(role: String): ImageVector = when (role) {
    "student" -> Icons.Outlined.School
    "guardian" -> Icons.Outlined.FamilyRestroom
    "teacher" -> Icons.Outlined.Groups
    else -> Icons.Outlined.Person
}

@Composable
private fun RoleCard(icon: ImageVector, title: String, subtitle: String, selected: Boolean, onClick: () -> Unit) {
    val colors = MsdThemeTokens.colors
    Row(
        Modifier
            .fillMaxWidth()
            .heightIn(min = 96.dp)
            .clip(RoundedCornerShape(MsdRadius.card))
            .background(if (selected) colors.accentSurface else colors.surface)
            .border(
                if (selected) 2.dp else 1.dp,
                if (selected) colors.primary else colors.outline,
                RoundedCornerShape(MsdRadius.card),
            )
            .clickable(onClick = onClick)
            .padding(16.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(28.dp))
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
            Text(subtitle, style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
        }
        Box(
            Modifier.size(24.dp).clip(CircleShape)
                .border(2.dp, if (selected) colors.primary else colors.interactiveOutline, CircleShape)
                .background(if (selected) colors.primary else colors.surface),
            contentAlignment = Alignment.Center,
        ) {
            if (selected) {
                Icon(Icons.Outlined.CheckCircle, contentDescription = "Selected", tint = colors.onPrimary, modifier = Modifier.size(16.dp))
            }
        }
    }
}

// ------------------------------------------------------------------- Shell

private fun navItems(role: String?): List<MsdNavItem> = when (role) {
    "teacher" -> listOf(
        MsdNavItem("Home", Icons.Outlined.Home),
        MsdNavItem("Classes", Icons.Outlined.Groups),
        MsdNavItem("Notices", Icons.Outlined.Notifications),
        MsdNavItem("More", Icons.Outlined.MoreHoriz),
    )
    else -> listOf(
        MsdNavItem("Home", Icons.Outlined.Home),
        MsdNavItem("Notices", Icons.Outlined.Notifications),
        MsdNavItem("Calendar", Icons.Outlined.CalendarMonth),
        MsdNavItem("More", Icons.Outlined.MoreHoriz),
    )
}

@Composable
private fun RoleShell(state: PortalState) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    var tab by remember(role) { mutableIntStateOf(0) }
    var route by remember(role) { mutableStateOf<Route?>(null) }
    var showChildSwitcher by remember { mutableStateOf(false) }

    LaunchedEffect(role) {
        if (state.dashboard == null) state.loadDashboard()
    }

    BackHandler(enabled = route != null) { route = null }
    BackHandler(enabled = route == null && tab != 0) { tab = 0 }

    Box(Modifier.fillMaxSize().background(colors.background)) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            val currentRoute = route
            if (currentRoute != null) {
                when (currentRoute) {
                    Route.Notices -> NoticesScreen(state) { route = Route.NoticeDetail(it) }
                    is Route.NoticeDetail -> NoticeDetailScreen(state, currentRoute.notice) { route = Route.Notices }
                    Route.Notifications -> NotificationsScreen(state) { route = null }
                    Route.Calendar -> CalendarScreen(state)
                    Route.AttendanceView -> AttendanceViewScreen(state) { route = null }
                    is Route.Register -> RegisterScreen(
                        state, currentRoute.sectionId, currentRoute.classLabel, currentRoute.date,
                    ) { route = null }
                    Route.Fees -> FeesScreen(state, onBack = { route = null }) { showChildSwitcher = true }
                    Route.Academics -> AcademicsHubScreen(
                        state, onBack = { route = null },
                        onHomework = { route = Route.Homework },
                        onResults = { route = Route.Results },
                    )
                    Route.Homework -> HomeworkScreen(state, onBack = { route = Route.Academics }) {
                        showChildSwitcher = true
                    }
                    Route.Results -> ResultsScreen(state, onBack = { route = Route.Academics }) {
                        showChildSwitcher = true
                    }
                    Route.TeacherAcademics -> TeacherAcademicsScreen(state) { route = null }
                }
            } else {
                when (tab) {
                    0 -> HomeTab(
                        state = state,
                        onRoute = { route = it },
                        onTab = { tab = it },
                        onSwitchChild = { showChildSwitcher = true },
                    )
                    1 -> if (role == "teacher") {
                        TeacherClassesScreen(state) { section ->
                            route = Route.Register(
                                section.sectionId, section.classLabel,
                                state.dashboard?.date ?: java.time.LocalDate.now().toString(),
                            )
                        }
                    } else {
                        NoticesScreen(state) { route = Route.NoticeDetail(it) }
                    }
                    2 -> if (role == "teacher") {
                        NoticesScreen(state) { route = Route.NoticeDetail(it) }
                    } else {
                        CalendarScreen(state)
                    }
                    else -> MoreTab(state) { route = Route.Notifications }
                }
            }
            Spacer(Modifier.height(110.dp))
        }
        Box(
            Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(bottom = 10.dp),
        ) {
            MsdGlassBottomNav(
                items = navItems(role),
                selectedIndex = tab,
                onSelect = { tab = it; route = null },
            )
        }
    }

    if (showChildSwitcher) {
        val children = state.dashboard?.children ?: emptyList()
        AlertDialog(
            onDismissRequest = { showChildSwitcher = false },
            title = { Text("My children") },
            text = {
                Column {
                    children.forEach { child ->
                        MsdListRow(
                            title = child.displayName,
                            subtitle = "${child.classLabel} · Adm. ${child.admissionNo ?: "—"}",
                            icon = Icons.Outlined.School,
                            pill = if (child.studentId == state.selectedChild?.studentId) {
                                "Selected" to PillTone.Accent
                            } else null,
                            onClick = {
                                // Atomic switch: every parent value reads from the
                                // selected child block of the same dashboard payload.
                                state.selectedChildId = child.studentId
                                showChildSwitcher = false
                            },
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Only children verified and linked by the school appear here.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = { showChildSwitcher = false }) { Text("Close") }
            },
        )
    }
}

// -------------------------------------------------------------------- Home

@Composable
private fun HomeTab(
    state: PortalState,
    onRoute: (Route) -> Unit,
    onTab: (Int) -> Unit,
    onSwitchChild: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    val dashboard = state.dashboard
    val user = state.user

    val contextLine = when (role) {
        "student" -> dashboard?.student?.let {
            "${it.classLabel} · Adm. ${it.admissionNo ?: "—"}"
        } ?: "Student"
        "guardian" -> "Parent · ${dashboard?.children?.size ?: 0} linked children"
        "teacher" -> "Teacher · ${dashboard?.assignedSections?.size ?: 0} assigned sections"
        else -> role?.let(::roleLabel) ?: ""
    }
    HomeHeader(
        name = user?.displayName ?: "MSD Portal",
        contextLine = contextLine,
        unreadNotifications = dashboard?.unreadNotifications ?: 0,
        onNotifications = { onRoute(Route.Notifications) },
    )
    ContentSheet {
        Row(verticalAlignment = Alignment.CenterVertically) {
            MsdDemoBadge("M6 · SYNTHETIC DEMO DATA")
            Spacer(Modifier.width(8.dp))
            Text(
                dashboard?.date?.let { formatDate(it) } ?: "",
                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
            )
        }
        Spacer(Modifier.height(8.dp))
        RefreshRow("Your dashboard", state.loadingDashboard) {
            scope.launch { state.loadDashboard() }
        }
        Spacer(Modifier.height(8.dp))
        if (state.dashboardCachedAt != null) {
            OfflineBanner(state.dashboardCachedAt!!, state.dashboardError) {
                scope.launch { state.loadDashboard() }
            }
            Spacer(Modifier.height(12.dp))
        }

        when {
            dashboard == null && state.loadingDashboard -> LoadingCard("Loading your dashboard…")
            dashboard == null -> ErrorCard(
                state.dashboardError ?: "Your dashboard is unavailable right now.",
            ) { scope.launch { state.loadDashboard() } }
            else -> {
                when (role) {
                    "student" -> StudentHome(state, dashboard, onRoute)
                    "guardian" -> GuardianHome(state, dashboard, onRoute, onSwitchChild)
                    "teacher" -> TeacherHome(state, dashboard, onRoute, onTab)
                    else -> StaffHome(state, dashboard, onRoute)
                }
                Spacer(Modifier.height(12.dp))
                LatestNoticesCard(dashboard) { onRoute(Route.NoticeDetail(it)) }
                Spacer(Modifier.height(12.dp))
                UpcomingEventsCard(dashboard) { onRoute(Route.Calendar) }
            }
        }
    }
}

@Composable
private fun MetricGrid(
    a: @Composable (Modifier) -> Unit,
    b: @Composable (Modifier) -> Unit,
    c: @Composable (Modifier) -> Unit,
    d: @Composable (Modifier) -> Unit,
) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        a(Modifier.weight(1f)); b(Modifier.weight(1f))
    }
    Spacer(Modifier.height(12.dp))
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        c(Modifier.weight(1f)); d(Modifier.weight(1f))
    }
}

@Composable
private fun StudentHome(state: PortalState, dashboard: Dashboard, onRoute: (Route) -> Unit) {
    val colors = MsdThemeTokens.colors
    val student = dashboard.student
    if (student == null) {
        EmptyCard(
            Icons.Outlined.School, "Student record unavailable",
            "Your student record could not be loaded. Please contact the school office if this continues.",
        )
        return
    }
    val attendance = student.attendance
    MetricGrid(
        a = { m ->
            MsdMetricCard(
                Icons.Outlined.CheckCircle, "Attendance",
                formatPercent(attendance?.percentage),
                modifier = m,
                caption = attendance?.let { "${it.present + it.late} of ${it.total} days" }
                    ?: "No submitted days yet",
                valueColor = colors.successText,
                onClick = { onRoute(Route.AttendanceView) },
            )
        },
        b = { m ->
            MsdMetricCard(
                Icons.Outlined.Notifications, "Notices",
                "${dashboard.unreadNotices} unread",
                modifier = m, caption = "Tap to open inbox",
                onClick = { onRoute(Route.Notices) },
            )
        },
        c = { m ->
            val hw = dashboard.homework ?: student.homework
            MsdMetricCard(
                Icons.AutoMirrored.Outlined.Assignment, "Homework",
                hw?.let { "${it.pending} pending" } ?: "Unavailable",
                modifier = m,
                caption = hw?.let {
                    if (it.overdue > 0) "${it.overdue} overdue · ${it.done} done"
                    else "${it.done} done"
                } ?: "Tap to open homework",
                valueColor = if ((hw?.overdue ?: 0) > 0) colors.error else colors.textPrimary,
                onClick = { onRoute(Route.Homework) },
            )
        },
        d = { m ->
            val latest = dashboard.latestResult ?: student.latestResult
            MsdMetricCard(
                Icons.AutoMirrored.Outlined.MenuBook, "Latest result",
                latest?.let { formatPercent(it.overallPercentage) } ?: "No result yet",
                modifier = m,
                caption = latest?.let {
                    listOfNotNull(it.term, it.overallGrade?.let { g -> "Grade $g" }).joinToString(" · ")
                } ?: "Published results appear here",
                valueColor = colors.successText,
                onClick = { onRoute(Route.Results) },
            )
        },
    )
    Spacer(Modifier.height(12.dp))
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        MsdMetricCard(
            Icons.AutoMirrored.Outlined.MenuBook, "Academics", "Homework & results",
            modifier = Modifier.weight(1f), caption = "Report card and subjects",
            onClick = { onRoute(Route.Academics) },
        )
        val dues = dashboard.fees ?: student.fees
        MsdMetricCard(
            Icons.Outlined.AccountBalanceWallet, "Fees due",
            dues?.let { formatPaiseINR(it.outstandingPaise) } ?: "Unavailable",
            modifier = Modifier.weight(1f),
            caption = dues?.let {
                when {
                    it.overdueCount > 0 -> "${it.overdueCount} overdue · read-only"
                    it.outstandingPaise > 0 && it.nextDueDate != null ->
                        "Next due ${formatDate(it.nextDueDate)} · read-only"
                    it.outstandingPaise > 0 -> "${it.openInvoices} open invoice(s) · read-only"
                    else -> "No dues outstanding · read-only"
                }
            } ?: "Tap to view fees · read-only",
            valueColor = if ((dues?.overdueCount ?: 0) > 0) colors.error else colors.textPrimary,
            onClick = { onRoute(Route.Fees) },
        )
    }
    Spacer(Modifier.height(16.dp))
    TimetableCard("Today's timetable", student.todayTimetable)
}

@Composable
private fun GuardianHome(
    state: PortalState,
    dashboard: Dashboard,
    onRoute: (Route) -> Unit,
    onSwitchChild: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    if (dashboard.children.isEmpty()) {
        EmptyCard(
            Icons.Outlined.FamilyRestroom, "No linked children",
            "No child is linked to your account yet. Please contact the school office to link your child.",
        )
        return
    }
    val child = state.selectedChild ?: dashboard.children.first()
    MsdContextSelector(
        label = "My children",
        title = child.displayName,
        subtitle = "${child.classLabel} · Adm. ${child.admissionNo ?: "—"}",
        onClick = onSwitchChild,
    )
    Spacer(Modifier.height(14.dp))
    val attendance = child.attendance
    MetricGrid(
        a = { m ->
            MsdMetricCard(
                Icons.Outlined.CheckCircle, "Attendance",
                formatPercent(attendance?.percentage),
                modifier = m,
                caption = attendance?.let { "${it.present + it.late} of ${it.total} days" }
                    ?: "No submitted days yet",
                valueColor = colors.successText,
                onClick = { onRoute(Route.AttendanceView) },
            )
        },
        b = { m ->
            MsdMetricCard(
                Icons.Outlined.Notifications, "Notices",
                "${dashboard.unreadNotices} unread",
                modifier = m, caption = "Tap to open inbox",
                onClick = { onRoute(Route.Notices) },
            )
        },
        c = { m ->
            val hw = child.homework
            MsdMetricCard(
                Icons.AutoMirrored.Outlined.Assignment, "Homework",
                hw?.let { "${it.pending} pending" } ?: "Unavailable",
                modifier = m,
                caption = hw?.let {
                    if (it.overdue > 0) "${it.overdue} overdue · ${it.done} done"
                    else "${it.done} done"
                } ?: "Tap to open homework",
                valueColor = if ((hw?.overdue ?: 0) > 0) colors.error else colors.textPrimary,
                onClick = { onRoute(Route.Homework) },
            )
        },
        d = { m ->
            val latest = child.latestResult
            MsdMetricCard(
                Icons.AutoMirrored.Outlined.MenuBook, "Latest result",
                latest?.let { formatPercent(it.overallPercentage) } ?: "No result yet",
                modifier = m,
                caption = latest?.let {
                    listOfNotNull(it.term, it.overallGrade?.let { g -> "Grade $g" }).joinToString(" · ")
                } ?: "Published results appear here",
                valueColor = colors.successText,
                onClick = { onRoute(Route.Results) },
            )
        },
    )
    Spacer(Modifier.height(12.dp))
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        MsdMetricCard(
            Icons.AutoMirrored.Outlined.MenuBook, "Academics", "Homework & results",
            modifier = Modifier.weight(1f), caption = "Report card and subjects",
            onClick = { onRoute(Route.Academics) },
        )
        val dues = child.fees
        MsdMetricCard(
            Icons.Outlined.AccountBalanceWallet, "Fees due",
            dues?.let { formatPaiseINR(it.outstandingPaise) } ?: "Unavailable",
            modifier = Modifier.weight(1f),
            caption = dues?.let {
                when {
                    it.overdueCount > 0 -> "${it.overdueCount} overdue for ${child.displayName.substringBefore(" ")}"
                    it.outstandingPaise > 0 && it.nextDueDate != null ->
                        "Next due ${formatDate(it.nextDueDate)}"
                    it.outstandingPaise > 0 -> "${it.openInvoices} open invoice(s)"
                    else -> "No dues outstanding"
                }
            } ?: "Tap to view fees and receipts",
            valueColor = if ((dues?.overdueCount ?: 0) > 0) colors.error else colors.textPrimary,
            onClick = { onRoute(Route.Fees) },
        )
    }
    Spacer(Modifier.height(16.dp))
    TimetableCard("${child.displayName.substringBefore(" ")}'s timetable today", child.todayTimetable)
}

@Composable
private fun TeacherHome(
    state: PortalState,
    dashboard: Dashboard,
    onRoute: (Route) -> Unit,
    onTab: (Int) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    MetricGrid(
        a = { m ->
            MsdMetricCard(
                Icons.Outlined.Groups, "Assigned classes",
                "${dashboard.assignedSections.size}",
                modifier = m,
                caption = dashboard.assignedSections.joinToString(", ") { it.classLabel }
                    .ifBlank { "None assigned yet" },
                onClick = { onTab(1) },
            )
        },
        b = { m ->
            MsdMetricCard(
                Icons.Outlined.CheckCircle, "Attendance today",
                if (dashboard.pendingAttendance.isEmpty()) "All submitted"
                else "${dashboard.pendingAttendance.size} pending",
                modifier = m,
                caption = "Classes still to submit",
                valueColor = if (dashboard.pendingAttendance.isEmpty()) colors.successText else colors.warningText,
                onClick = { onTab(1) },
            )
        },
        c = { m ->
            val hw = dashboard.teacherHomework
            MsdMetricCard(
                Icons.AutoMirrored.Outlined.Assignment, "Homework",
                hw?.let { "${it.pendingSubmissions} pending" } ?: "Unavailable",
                modifier = m,
                caption = hw?.let {
                    "${it.published} published · ${it.drafts} drafts" +
                        if (it.overdueItems > 0) " · ${it.overdueItems} overdue" else ""
                } ?: "Tap to set homework",
                valueColor = if ((hw?.overdueItems ?: 0) > 0) colors.warningText else colors.textPrimary,
                onClick = { onRoute(Route.TeacherAcademics) },
            )
        },
        d = { m ->
            MsdMetricCard(
                Icons.Outlined.Notifications, "Notices",
                "${dashboard.unreadNotices} unread",
                modifier = m, caption = "Tap to open inbox",
                onClick = { onRoute(Route.Notices) },
            )
        },
    )
    Spacer(Modifier.height(12.dp))
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        val counts = dashboard.assessmentCounts
        MsdMetricCard(
            Icons.AutoMirrored.Outlined.MenuBook, "Marks queue",
            "${counts["draft"] ?: 0} drafts",
            modifier = Modifier.weight(1f),
            caption = "${counts["submitted"] ?: 0} in review · ${counts["approved"] ?: 0} approved · " +
                "${counts["published"] ?: 0} published",
            onClick = { onRoute(Route.TeacherAcademics) },
        )
        MsdMetricCard(
            Icons.Outlined.Schedule, "Lessons today",
            "${dashboard.todayTimetable.size}",
            modifier = Modifier.weight(1f),
            caption = dashboard.todayTimetable.firstOrNull()?.let {
                "First: ${it.subject} ${it.startTime}"
            } ?: "No lessons today",
            onClick = { onTab(1) },
        )
    }
    if (dashboard.pendingAttendance.isNotEmpty()) {
        Spacer(Modifier.height(16.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Attendance pending today")
                dashboard.pendingAttendance.forEach { day ->
                    MsdListRow(
                        title = day.classLabel,
                        subtitle = "${day.marked}/${day.total} marked · ${attendanceStatusLabel(day.status)}",
                        icon = Icons.Outlined.CheckCircle,
                        pill = "Pending" to PillTone.Warning,
                        showChevron = true,
                        onClick = {
                            onRoute(
                                Route.Register(
                                    day.sectionId, day.classLabel,
                                    day.date ?: dashboard.date ?: java.time.LocalDate.now().toString(),
                                ),
                            )
                        },
                    )
                }
            }
        }
    }
    Spacer(Modifier.height(12.dp))
    TimetableCard("My lessons today", dashboard.todayTimetable)
}

@Composable
private fun StaffHome(state: PortalState, dashboard: Dashboard, onRoute: (Route) -> Unit) {
    val colors = MsdThemeTokens.colors
    if (dashboard.readOnly) {
        MsdCard {
            Text(
                "Read-only view for the ${roleLabel(dashboard.role)} role.",
                style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
            )
        }
        Spacer(Modifier.height(12.dp))
    }
    MetricGrid(
        a = { m ->
            MsdMetricCard(
                Icons.Outlined.School, "Students",
                dashboard.students?.toString() ?: "Unavailable",
                modifier = m, caption = "Enrolled students",
            )
        },
        b = { m ->
            MsdMetricCard(
                Icons.Outlined.Groups, "Sections",
                dashboard.sections?.toString() ?: "Unavailable",
                modifier = m,
                caption = dashboard.attendanceToday?.let {
                    "Attendance pending: ${it.intOr("pending")}"
                } ?: "School sections",
            )
        },
        c = { m ->
            MsdMetricCard(
                Icons.Outlined.Notifications, "Notices",
                "${dashboard.unreadNotices} unread",
                modifier = m,
                caption = dashboard.noticesPublished?.let { "$it published" } ?: "Tap to open inbox",
                onClick = { onRoute(Route.Notices) },
            )
        },
        d = { m ->
            MsdMetricCard(
                Icons.Outlined.CalendarMonth, "Upcoming events",
                dashboard.upcomingEventsCount?.toString() ?: "${dashboard.upcomingEvents.size}",
                modifier = m, caption = "Next 30 days",
                onClick = { onRoute(Route.Calendar) },
            )
        },
    )
    if (dashboard.attendanceToday != null) {
        val today = dashboard.attendanceToday
        Spacer(Modifier.height(16.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Attendance today")
                Text(
                    "Submitted ${today.intOr("submitted")} · Locked ${today.intOr("locked")} · " +
                        "Draft ${today.intOr("draft")} · Not started ${today.intOr("not_started")} " +
                        "of ${today.intOr("sections")} sections.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            }
        }
    }
    if (dashboard.role == "school_admin" || dashboard.role == "principal") {
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Academics queues")
                Text(
                    "Homework: ${dashboard.homeworkCounts["published"] ?: 0} published · " +
                        "${dashboard.homeworkCounts["draft"] ?: 0} drafts · " +
                        "${dashboard.homeworkCounts["archived"] ?: 0} archived.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    "Results awaiting approval: ${dashboard.assessmentsAwaitingApproval ?: 0} · " +
                        "awaiting publication: ${dashboard.assessmentsAwaitingPublication ?: 0} · " +
                        "published: ${dashboard.assessmentCounts["published"] ?: 0}. " +
                        "Approval and publication are done in the admin console.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            }
        }
    }
    if (dashboard.role in listOf("accounts", "school_admin", "principal")) {
        Spacer(Modifier.height(12.dp))
        val finance = dashboard.finance
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            MsdMetricCard(
                Icons.Outlined.AccountBalanceWallet, "Fees outstanding",
                finance?.let { formatPaiseINR(it.outstandingTotalPaise) } ?: "Unavailable",
                modifier = Modifier.weight(1f),
                caption = finance?.let {
                    if (it.overdueCount > 0) "${it.overdueCount} overdue · ${it.openInvoices} open"
                    else "${it.openInvoices} open invoice(s)"
                } ?: "Tap for the fees summary",
                valueColor = if ((finance?.overdueCount ?: 0) > 0) colors.error
                else colors.textPrimary,
                onClick = { onRoute(Route.Fees) },
            )
            MsdMetricCard(
                Icons.Outlined.CheckCircle, "Collections today",
                finance?.let { formatPaiseINR(it.collectionsTodayPaise) } ?: "Unavailable",
                modifier = Modifier.weight(1f),
                caption = finance?.let { "${it.collectionsTodayCount} payment(s) today" }
                    ?: "Tap for the fees summary",
                valueColor = colors.successText,
                onClick = { onRoute(Route.Fees) },
            )
        }
        if (dashboard.role == "principal") {
            Spacer(Modifier.height(8.dp))
            Text(
                "Fees summary is read-only for the Principal role.",
                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
            )
        }
    }
}

@Composable
private fun TimetableCard(title: String, periods: List<Period>) {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Column {
            MsdSectionTitle(title)
            if (periods.isEmpty()) {
                Text(
                    "No periods today (holiday, Sunday, or no published timetable).",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            } else {
                periods.forEach { period ->
                    MsdListRow(
                        title = "Period ${period.periodNo} · ${period.subject}",
                        subtitle = listOfNotNull(
                            "${period.startTime}–${period.endTime}",
                            period.teacher,
                            period.room?.let { "Room $it" },
                            period.sectionLabel.ifBlank { null },
                        ).joinToString(" · "),
                        icon = Icons.Outlined.Schedule,
                    )
                }
            }
        }
    }
}

@Composable
private fun LatestNoticesCard(dashboard: Dashboard, onOpen: (Notice) -> Unit) {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Column {
            MsdSectionTitle("Latest notices")
            if (dashboard.latestNotices.isEmpty()) {
                Text(
                    "No notices right now.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            } else {
                dashboard.latestNotices.forEach { notice ->
                    NoticeRow(notice) { onOpen(notice) }
                }
            }
        }
    }
}

@Composable
private fun UpcomingEventsCard(dashboard: Dashboard, onOpenCalendar: () -> Unit) {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Column {
            MsdSectionTitle("Upcoming events", actionText = "Calendar", onAction = onOpenCalendar)
            if (dashboard.upcomingEvents.isEmpty()) {
                Text(
                    "No upcoming events.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
            } else {
                dashboard.upcomingEvents.forEach { event ->
                    MsdListRow(
                        title = event.title,
                        subtitle = listOfNotNull(formatEventWhen(event), event.location)
                            .filter { it.isNotBlank() }.joinToString(" · "),
                        icon = Icons.AutoMirrored.Outlined.EventNote,
                        pill = event.category.replaceFirstChar { it.uppercase() } to PillTone.Info,
                        showChevron = true,
                        onClick = onOpenCalendar,
                    )
                }
            }
        }
    }
}

// -------------------------------------------------------------------- More

@Composable
private fun MoreTab(state: PortalState, onNotifications: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val scope = rememberCoroutineScope()
    val role = state.activeRole
    var baseUrl by remember { mutableStateOf(state.store.baseUrl) }
    var baseUrlSaved by remember { mutableStateOf(false) }
    var signingOut by remember { mutableStateOf(false) }

    HomeHeader(
        name = state.user?.displayName ?: "MSD Portal",
        contextLine = listOfNotNull(
            role?.let(::roleLabel),
            state.user?.identifier,
        ).joinToString(" · "),
        unreadNotifications = state.dashboard?.unreadNotifications ?: 0,
        onNotifications = onNotifications,
    )
    ContentSheet {
        MsdDemoBadge("M6 · SYNTHETIC DEMO DATA")
        Spacer(Modifier.height(14.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Appearance")
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    MsdChip("System", state.themeMode == ThemeMode.System, { state.themeMode = ThemeMode.System })
                    MsdChip("Light", state.themeMode == ThemeMode.Light, { state.themeMode = ThemeMode.Light })
                    MsdChip("Dark", state.themeMode == ThemeMode.Dark, { state.themeMode = ThemeMode.Dark })
                }
                Spacer(Modifier.height(8.dp))
                SettingSwitchRow(
                    icon = Icons.Outlined.DarkMode,
                    title = "Reduce motion",
                    subtitle = "Calmer transitions, no spring bounce",
                    checked = state.reduceMotion,
                    onChecked = { state.reduceMotion = it },
                )
                SettingSwitchRow(
                    icon = Icons.Outlined.Visibility,
                    title = "Glass navigation",
                    subtitle = "Off = solid navigation bar (reduced effects)",
                    checked = state.glassEnabled,
                    onChecked = { state.glassEnabled = it },
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Server")
                Spacer(Modifier.height(8.dp))
                MsdField(
                    label = "Server address",
                    value = baseUrl,
                    onValueChange = { baseUrl = it; baseUrlSaved = false },
                    placeholder = SessionStore.DEFAULT_BASE_URL,
                    helper = "Emulator: http://10.0.2.2:8000 · Physical phone: laptop Wi-Fi IP " +
                        "(same Wi-Fi, backend on --host 0.0.0.0). Production must use HTTPS.",
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                )
                Spacer(Modifier.height(10.dp))
                MsdSecondaryButton("Save server address", onClick = {
                    state.store.baseUrl = baseUrl
                    baseUrl = state.store.baseUrl
                    baseUrlSaved = true
                    scope.launch { state.loadDashboard() }
                })
                if (baseUrlSaved) {
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Saved. Dashboard refreshed from the new address.",
                        style = MaterialTheme.typography.bodySmall, color = colors.successText,
                    )
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("About this build")
                Spacer(Modifier.height(6.dp))
                Text(
                    "MSD Public School Portal, milestone M6 (hardening): real sign-in, role " +
                        "dashboards, attendance, notices, homework, marks entry, published " +
                        "results/report cards, and fees with invoices and receipts connected " +
                        "to the school server. Sign-in tokens are encrypted with the Android " +
                        "Keystore; upgrading from an earlier build signs you out once. Demo " +
                        "data is synthetic. Online payment is not enabled — the school has " +
                        "not chosen a provider yet; push notifications and file attachments " +
                        "are also not enabled.",
                    style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary,
                )
                Spacer(Modifier.height(10.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    SchoolLogoTile(48)
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text("MSD Public School", style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
                        Text("Version $APP_VERSION", style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
                    }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        if (state.roles.size > 1) {
            MsdSecondaryButton("Switch role", onClick = { state.stage = Stage.RoleSelect })
            Spacer(Modifier.height(10.dp))
        }
        Box(
            Modifier
                .fillMaxWidth()
                .heightIn(min = 52.dp)
                .clip(RoundedCornerShape(MsdRadius.button))
                .border(1.dp, colors.error.copy(alpha = 0.6f), RoundedCornerShape(MsdRadius.button))
                .background(colors.errorSurface)
                .clickable(
                    enabled = !signingOut,
                    role = androidx.compose.ui.semantics.Role.Button,
                ) {
                    signingOut = true
                    scope.launch {
                        state.logout()
                        state.stage = Stage.SignIn
                    }
                }
                .padding(14.dp),
            contentAlignment = Alignment.Center,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.AutoMirrored.Outlined.Logout, contentDescription = null, tint = colors.error, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
                Text(
                    if (signingOut) "Signing out…" else "Sign out",
                    style = MaterialTheme.typography.labelLarge, color = colors.error,
                )
            }
        }
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Outlined.SwapHoriz, contentDescription = null, tint = colors.textMuted, modifier = Modifier.size(16.dp))
            Spacer(Modifier.width(6.dp))
            Text(
                "Version $APP_VERSION · ${role?.let(::roleLabel) ?: ""}",
                style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
            )
        }
    }
}

@Composable
private fun SettingSwitchRow(
    icon: ImageVector,
    title: String,
    subtitle: String,
    checked: Boolean,
    onChecked: (Boolean) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    Row(
        Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(22.dp))
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
            Text(subtitle, style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
        }
        Switch(
            checked = checked,
            onCheckedChange = onChecked,
            colors = SwitchDefaults.colors(
                checkedThumbColor = colors.onPrimary,
                checkedTrackColor = colors.primary,
                uncheckedThumbColor = colors.surface,
                uncheckedTrackColor = colors.surfaceSubtle,
                uncheckedBorderColor = colors.interactiveOutline,
            ),
        )
    }
}
