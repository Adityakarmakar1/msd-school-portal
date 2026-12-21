package `in`.msdpublicschool.portal

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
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
import androidx.compose.material.icons.automirrored.outlined.EventNote
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.automirrored.outlined.MenuBook
import androidx.compose.material.icons.outlined.AccountBalanceWallet
import androidx.compose.material.icons.outlined.CalendarMonth
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.EmojiEvents
import androidx.compose.material.icons.outlined.FamilyRestroom
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.MoreHoriz
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.SwapHoriz
import androidx.compose.material.icons.outlined.TaskAlt
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.AlertDialog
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
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import `in`.msdpublicschool.portal.designsystem.MsdAttendanceRing
import `in`.msdpublicschool.portal.designsystem.MsdAvatarInitials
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
import `in`.msdpublicschool.portal.designsystem.MsdStatusPill
import `in`.msdpublicschool.portal.designsystem.MsdTheme
import `in`.msdpublicschool.portal.designsystem.MsdThemeTokens
import `in`.msdpublicschool.portal.designsystem.PillTone
import kotlinx.coroutines.delay

enum class Role(val label: String) { Student("Student"), Parent("Parent"), Teacher("Teacher") }
enum class ThemeMode { System, Light, Dark }
private enum class Stage { Splash, SignIn, RoleSelect, Shell }

@Composable
fun MsdApp() {
    var themeMode by remember { mutableStateOf(ThemeMode.System) }
    var reduceMotion by remember { mutableStateOf(false) }
    var glassEnabled by remember { mutableStateOf(true) }
    val dark = when (themeMode) {
        ThemeMode.System -> isSystemInDarkTheme()
        ThemeMode.Light -> false
        ThemeMode.Dark -> true
    }
    MsdTheme(darkTheme = dark, reduceMotion = reduceMotion, glassEnabled = glassEnabled) {
        var stage by remember { mutableStateOf(Stage.Splash) }
        var role by remember { mutableStateOf(Role.Student) }
        when (stage) {
            Stage.Splash -> SplashScreen(onDone = { stage = Stage.SignIn })
            Stage.SignIn -> SignInScreen(onSignedIn = { stage = Stage.RoleSelect })
            Stage.RoleSelect -> RoleSelectScreen(
                onBack = { stage = Stage.SignIn },
                onSelect = { role = it; stage = Stage.Shell },
            )
            Stage.Shell -> RoleShell(
                role = role,
                themeMode = themeMode,
                onThemeMode = { themeMode = it },
                reduceMotion = reduceMotion,
                onReduceMotion = { reduceMotion = it },
                glassEnabled = glassEnabled,
                onGlassEnabled = { glassEnabled = it },
                onSwitchRole = { stage = Stage.RoleSelect },
                onSignOut = { stage = Stage.SignIn },
            )
        }
    }
}

/** Official logo, unmodified, always inside a white rounded tile (it has a white background). */
@Composable
fun SchoolLogoTile(sizeDp: Int = 104) {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier
            .size(sizeDp.dp)
            .clip(RoundedCornerShape(24.dp))
            .background(androidx.compose.ui.graphics.Color.White)
            .border(1.dp, colors.outline, RoundedCornerShape(24.dp))
            .padding(8.dp)
            .semantics { contentDescription = "MSD Public School logo" },
        contentAlignment = Alignment.Center,
    ) {
        Image(
            painter = painterResource(R.drawable.school_logo),
            contentDescription = null,
            modifier = Modifier.fillMaxSize(),
            contentScale = ContentScale.Fit,
        )
    }
}

@Composable
private fun SplashScreen(onDone: () -> Unit) {
    val colors = MsdThemeTokens.colors
    val reduce = MsdThemeTokens.reduceMotion
    LaunchedEffect(Unit) {
        delay(if (reduce) 600 else 1600)
        onDone()
    }
    Box(
        Modifier
            .fillMaxSize()
            .background(Brush.verticalGradient(listOf(colors.header, colors.headerDeep)))
            .clickable { onDone() }
            .statusBarsPadding()
            .padding(24.dp),
        contentAlignment = Alignment.Center,
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            SchoolLogoTile(116)
            Spacer(Modifier.height(24.dp))
            Text(DemoData.schoolName, style = MaterialTheme.typography.headlineMedium, color = colors.headerText, textAlign = TextAlign.Center)
            Spacer(Modifier.height(6.dp))
            Text(
                "${DemoData.schoolPlace}, ${DemoData.schoolRegion}",
                style = MaterialTheme.typography.bodyLarge,
                color = colors.headerMuted,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(20.dp))
            MsdDemoBadge()
            Spacer(Modifier.height(12.dp))
            Text(
                "Demo slice for school review · synthetic data only",
                style = MaterialTheme.typography.bodySmall,
                color = colors.headerMuted,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
private fun SignInScreen(onSignedIn: () -> Unit) {
    val colors = MsdThemeTokens.colors
    var identifier by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var showPassword by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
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
                Text(DemoData.schoolName, style = MaterialTheme.typography.titleLarge, color = colors.headerText)
                Text(DemoData.schoolPlace, style = MaterialTheme.typography.bodyMedium, color = colors.headerMuted)
            }
        }
        Column(Modifier.padding(horizontal = MsdSpacing.gutter, vertical = 24.dp)) {
            Text("Sign in", style = MaterialTheme.typography.headlineMedium, color = colors.textPrimary)
            Spacer(Modifier.height(6.dp))
            Text("Access your school account", style = MaterialTheme.typography.bodyLarge, color = colors.textSecondary)
            Spacer(Modifier.height(12.dp))
            MsdDemoBadge()
            Spacer(Modifier.height(8.dp))
            Text(
                "Demo only: enter any ID and password. No real account is checked and nothing is sent anywhere.",
                style = MaterialTheme.typography.bodySmall,
                color = colors.textSecondary,
            )
            Spacer(Modifier.height(20.dp))
            MsdField(
                label = "Admission No. / Staff ID / Username",
                value = identifier,
                onValueChange = { identifier = it; error = null },
                placeholder = "e.g. DEMO-1042",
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
            }
            Spacer(Modifier.height(24.dp))
            MsdPrimaryButton(
                text = "Login (demo)",
                onClick = {
                    if (identifier.isBlank() || password.isBlank()) {
                        error = "Enter an ID and password to continue the demo."
                    } else {
                        onSignedIn()
                    }
                },
            )
            Spacer(Modifier.height(12.dp))
            Box(Modifier.fillMaxWidth().heightIn(min = 48.dp), contentAlignment = Alignment.Center) {
                Text(
                    "Forgot password? Available in the full app with school-issued accounts.",
                    style = MaterialTheme.typography.bodySmall,
                    color = colors.textMuted,
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
private fun RoleSelectScreen(onBack: () -> Unit, onSelect: (Role) -> Unit) {
    val colors = MsdThemeTokens.colors
    var selected by remember { mutableStateOf(Role.Student) }
    BackHandler { onBack() }
    Column(
        Modifier.fillMaxSize().background(colors.background).statusBarsPadding()
            .verticalScroll(rememberScrollState()).padding(horizontal = MsdSpacing.gutter, vertical = 20.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            SchoolLogoTile(56)
            Spacer(Modifier.width(12.dp))
            Column {
                Text(DemoData.schoolName, style = MaterialTheme.typography.titleMedium, color = colors.textPrimary)
                Text(DemoData.schoolPlace, style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
            }
        }
        Spacer(Modifier.height(28.dp))
        Text("Select your role", style = MaterialTheme.typography.headlineMedium, color = colors.textPrimary)
        Spacer(Modifier.height(6.dp))
        Text(
            "In the full app, only roles granted by the school appear here. For this demo you can preview all three.",
            style = MaterialTheme.typography.bodyMedium,
            color = colors.textSecondary,
        )
        Spacer(Modifier.height(20.dp))
        RoleCard(
            icon = Icons.Outlined.School, title = "Student",
            subtitle = "Attendance, timetable, homework, results and notices",
            selected = selected == Role.Student,
        ) { selected = Role.Student }
        Spacer(Modifier.height(12.dp))
        RoleCard(
            icon = Icons.Outlined.FamilyRestroom, title = "Parent",
            subtitle = "Your linked children's progress, attendance, fees and leave",
            selected = selected == Role.Parent,
        ) { selected = Role.Parent }
        Spacer(Modifier.height(12.dp))
        RoleCard(
            icon = Icons.Outlined.Groups, title = "Teacher",
            subtitle = "Classes, attendance, homework and marks for assigned classes",
            selected = selected == Role.Teacher,
        ) { selected = Role.Teacher }
        Spacer(Modifier.height(24.dp))
        MsdPrimaryButton(text = "Continue as ${selected.label} (demo)", onClick = { onSelect(selected) })
        Spacer(Modifier.height(12.dp))
        MsdDemoBadge()
    }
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

private fun navItems(role: Role): List<MsdNavItem> = when (role) {
    Role.Student, Role.Parent -> listOf(
        MsdNavItem("Home", Icons.Outlined.Home),
        MsdNavItem("Academics", Icons.AutoMirrored.Outlined.MenuBook),
        MsdNavItem("Fees", Icons.Outlined.AccountBalanceWallet),
        MsdNavItem("More", Icons.Outlined.MoreHoriz),
    )
    Role.Teacher -> listOf(
        MsdNavItem("Home", Icons.Outlined.Home),
        MsdNavItem("Classes", Icons.Outlined.Groups),
        MsdNavItem("Tasks", Icons.Outlined.TaskAlt),
        MsdNavItem("More", Icons.Outlined.MoreHoriz),
    )
}

@Composable
private fun RoleShell(
    role: Role,
    themeMode: ThemeMode,
    onThemeMode: (ThemeMode) -> Unit,
    reduceMotion: Boolean,
    onReduceMotion: (Boolean) -> Unit,
    glassEnabled: Boolean,
    onGlassEnabled: (Boolean) -> Unit,
    onSwitchRole: () -> Unit,
    onSignOut: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    var tab by remember(role) { mutableIntStateOf(0) }
    var childIndex by remember { mutableIntStateOf(0) }
    var demoDialog by remember { mutableStateOf<String?>(null) }
    var showChildSwitcher by remember { mutableStateOf(false) }
    val child = DemoData.parentChildren[childIndex]

    BackHandler(enabled = tab != 0) { tab = 0 }

    Box(Modifier.fillMaxSize().background(colors.background)) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            when (tab) {
                0 -> HomeTab(
                    role = role,
                    child = child,
                    onSwitchChild = { showChildSwitcher = true },
                    onGoTab = { tab = it },
                    onDemoAction = { demoDialog = it },
                )
                1 -> when (role) {
                    Role.Teacher -> TeacherClassesTab(onDemoAction = { demoDialog = it })
                    Role.Student -> AcademicsTab(DemoData.student)
                    Role.Parent -> AcademicsTab(child)
                }
                2 -> when (role) {
                    Role.Teacher -> TeacherTasksTab(onDemoAction = { demoDialog = it })
                    Role.Student -> FeesTab(DemoData.student, isParent = false)
                    Role.Parent -> FeesTab(child, isParent = true)
                }
                else -> MoreTab(
                    role = role,
                    child = child,
                    themeMode = themeMode,
                    onThemeMode = onThemeMode,
                    reduceMotion = reduceMotion,
                    onReduceMotion = onReduceMotion,
                    glassEnabled = glassEnabled,
                    onGlassEnabled = onGlassEnabled,
                    onSwitchRole = onSwitchRole,
                    onSignOut = onSignOut,
                )
            }
            Spacer(Modifier.height(110.dp))
        }
        Box(
            Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(bottom = 10.dp),
        ) {
            MsdGlassBottomNav(
                items = navItems(role),
                selectedIndex = tab,
                onSelect = { tab = it },
            )
        }
    }

    if (showChildSwitcher) {
        AlertDialog(
            onDismissRequest = { showChildSwitcher = false },
            title = { Text("My children (demo)") },
            text = {
                Column {
                    DemoData.parentChildren.forEachIndexed { index, c ->
                        MsdListRow(
                            title = c.name,
                            subtitle = "${c.classSection} · Adm. ${c.admissionId}",
                            icon = Icons.Outlined.School,
                            pill = if (index == childIndex) "Selected" to PillTone.Accent else null,
                            onClick = { childIndex = index; showChildSwitcher = false },
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "In the full app, only children verified and linked by the school appear here.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = { showChildSwitcher = false }) { Text("Close") }
            },
        )
    }

    if (demoDialog != null) {
        AlertDialog(
            onDismissRequest = { demoDialog = null },
            title = { Text("Demo only") },
            text = { Text(demoDialog!!) },
            confirmButton = {
                TextButton(onClick = { demoDialog = null }) { Text("Got it") }
            },
        )
    }
}

@Composable
private fun HomeHeader(name: String, contextLine: String, unread: Int = 2) {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier
            .fillMaxWidth()
            .background(Brush.verticalGradient(listOf(colors.header, colors.headerDeep)))
            .statusBarsPadding()
            .padding(horizontal = MsdSpacing.gutter, vertical = 18.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            MsdAvatarInitials(name, 48)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text("Good morning", style = MaterialTheme.typography.bodySmall, color = colors.headerMuted)
                Text(name, style = MaterialTheme.typography.titleLarge, color = colors.headerText)
                Text(contextLine, style = MaterialTheme.typography.bodySmall, color = colors.headerMuted)
            }
            Box {
                IconButton(onClick = { /* badge is informational in demo; notices are on Home */ }) {
                    Icon(Icons.Outlined.Notifications, contentDescription = "Notifications, $unread unread (demo)", tint = colors.headerText)
                }
                Box(
                    Modifier.align(Alignment.TopEnd).size(18.dp).clip(CircleShape).background(colors.primary),
                    contentAlignment = Alignment.Center,
                ) {
                    Text("$unread", style = MaterialTheme.typography.labelMedium, color = colors.onPrimary, fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}

@Composable
private fun ContentSheet(content: @Composable () -> Unit) {
    val colors = MsdThemeTokens.colors
    Column(
        Modifier
            .fillMaxWidth()
            .padding(top = 0.dp)
            .clip(RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp))
            .background(colors.background)
            .padding(horizontal = MsdSpacing.gutter, vertical = 16.dp),
    ) { content() }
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
private fun NoticesCard() {
    val colors = MsdThemeTokens.colors
    MsdCard {
        Column {
            MsdSectionTitle("Latest notices")
            Spacer(Modifier.height(4.dp))
            DemoData.notices.take(3).forEach { notice ->
                MsdListRow(
                    title = notice.title,
                    subtitle = notice.meta,
                    icon = Icons.Outlined.Notifications,
                    pill = if (notice.isNew) "New" to PillTone.Warning else notice.category to PillTone.Info,
                )
            }
            Text(
                "Demo notices — in the full app these come from the school office.",
                style = MaterialTheme.typography.bodySmall,
                color = colors.textMuted,
            )
        }
    }
}

@Composable
private fun HomeTab(
    role: Role,
    child: ChildProfile,
    onSwitchChild: () -> Unit,
    onGoTab: (Int) -> Unit,
    onDemoAction: (String) -> Unit,
) {
    val colors = MsdThemeTokens.colors
    when (role) {
        Role.Student -> {
            val s = DemoData.student
            HomeHeader(s.name, "${s.classSection} · Adm. ${s.admissionId}")
            ContentSheet {
                MsdDemoBadge()
                Spacer(Modifier.height(14.dp))
                MetricGrid(
                    a = { m ->
                        MsdMetricCard(
                            Icons.Outlined.CheckCircle, "Attendance", "${s.attendancePercent}%",
                            modifier = m, caption = "${s.presentDays} of ${s.eligibleDays} days",
                            valueColor = colors.successText, onClick = { onGoTab(1) },
                        )
                    },
                    b = { m ->
                        MsdMetricCard(
                            Icons.Outlined.AccountBalanceWallet, "Fees due", rupees(s.totalDueRupees),
                            modifier = m, caption = "Read-only for students", onClick = { onGoTab(2) },
                        )
                    },
                    c = { m ->
                        MsdMetricCard(
                            Icons.AutoMirrored.Outlined.Assignment, "Homework", "${s.pendingHomework} pending",
                            modifier = m, caption = "Tap to view", onClick = { onGoTab(1) },
                        )
                    },
                    d = { m ->
                        MsdMetricCard(
                            Icons.Outlined.EmojiEvents, "Result", "${"%.1f".format(s.resultPercent)}%",
                            modifier = m, caption = "Grade ${s.overallGrade} · demo", onClick = { onGoTab(1) },
                        )
                    },
                )
                Spacer(Modifier.height(16.dp))
                MsdCard {
                    Column {
                        MsdSectionTitle("Today's timetable", actionText = "View all", onAction = { onGoTab(1) })
                        DemoData.studentTimetable.take(3).forEach { p ->
                            MsdListRow(
                                title = "${p.label} · ${p.subject}",
                                subtitle = "${p.time} · ${p.detail}",
                                icon = Icons.Outlined.Schedule,
                            )
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                NoticesCard()
            }
        }
        Role.Parent -> {
            HomeHeader(DemoData.parentName, "Parent · ${DemoData.parentChildren.size} linked children (demo)")
            ContentSheet {
                MsdDemoBadge()
                Spacer(Modifier.height(14.dp))
                MsdContextSelector(
                    label = "My children",
                    title = child.name,
                    subtitle = "${child.classSection} · Adm. ${child.admissionId}",
                    onClick = onSwitchChild,
                )
                Spacer(Modifier.height(14.dp))
                MetricGrid(
                    a = { m ->
                        MsdMetricCard(
                            Icons.Outlined.CheckCircle, "Attendance", "${child.attendancePercent}%",
                            modifier = m, caption = "${child.presentDays} of ${child.eligibleDays} days",
                            valueColor = colors.successText, onClick = { onGoTab(1) },
                        )
                    },
                    b = { m ->
                        MsdMetricCard(
                            Icons.Outlined.AccountBalanceWallet, "Fees due", rupees(child.totalDueRupees),
                            modifier = m, caption = child.name.substringBefore(" "), onClick = { onGoTab(2) },
                        )
                    },
                    c = { m ->
                        MsdMetricCard(
                            Icons.AutoMirrored.Outlined.Assignment, "Homework", "${child.pendingHomework} pending",
                            modifier = m, caption = "Tap to view", onClick = { onGoTab(1) },
                        )
                    },
                    d = { m ->
                        MsdMetricCard(
                            Icons.Outlined.EmojiEvents, "Result", "${"%.1f".format(child.resultPercent)}%",
                            modifier = m, caption = "Grade ${child.overallGrade} · demo", onClick = { onGoTab(1) },
                        )
                    },
                )
                Spacer(Modifier.height(16.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Box(Modifier.weight(1f)) {
                        MsdSecondaryButton("Apply for leave (demo)", onClick = {
                            onDemoAction("Leave requests are not submitted in this demo. In the full app, the request goes to the school office for approval and then updates attendance.")
                        })
                    }
                    Box(Modifier.weight(1f)) {
                        MsdSecondaryButton("Book PTM (demo)", onClick = {
                            onDemoAction("PTM booking is not active in this demo. In the full app, you would pick a teacher and an available time slot here.")
                        })
                    }
                }
                Spacer(Modifier.height(12.dp))
                NoticesCard()
            }
        }
        Role.Teacher -> {
            val pendingAttendance = DemoData.teacherClasses.count { it.attendanceStatus == "Pending" }
            HomeHeader(DemoData.teacherName, "${DemoData.teacherSubject} Teacher · ${DemoData.teacherId}")
            ContentSheet {
                MsdDemoBadge()
                Spacer(Modifier.height(14.dp))
                MetricGrid(
                    a = { m ->
                        MsdMetricCard(
                            Icons.Outlined.Groups, "Assigned classes", "${DemoData.teacherClasses.size}",
                            modifier = m, caption = DemoData.teacherClasses.joinToString(", ") { it.classSection },
                            onClick = { onGoTab(1) },
                        )
                    },
                    b = { m ->
                        MsdMetricCard(
                            Icons.Outlined.Schedule, "Next lesson", "VIII – A",
                            modifier = m, caption = "Mathematics · Room 12", onClick = { onGoTab(1) },
                        )
                    },
                    c = { m ->
                        MsdMetricCard(
                            Icons.Outlined.CheckCircle, "Attendance", "$pendingAttendance pending",
                            modifier = m, caption = "Classes to mark today",
                            valueColor = colors.warningText, onClick = { onGoTab(2) },
                        )
                    },
                    d = { m ->
                        MsdMetricCard(
                            Icons.AutoMirrored.Outlined.Assignment, "Grading", "${DemoData.teacherGradingPending} submissions",
                            modifier = m, caption = "Awaiting review", onClick = { onGoTab(2) },
                        )
                    },
                )
                Spacer(Modifier.height(16.dp))
                MsdCard {
                    Column {
                        MsdSectionTitle("My classes", actionText = "View all", onAction = { onGoTab(1) })
                        DemoData.teacherClasses.forEach { c ->
                            MsdListRow(
                                title = "${c.classSection} · ${c.subject}",
                                subtitle = "${c.students} students (demo)",
                                icon = Icons.Outlined.Groups,
                                pill = c.attendanceStatus to if (c.attendanceStatus == "Submitted") PillTone.Success else PillTone.Warning,
                                showChevron = true,
                                onClick = { onGoTab(1) },
                            )
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                NoticesCard()
            }
        }
    }
}

@Composable
private fun DetailHeader(title: String, subtitle: String? = null) {
    val colors = MsdThemeTokens.colors
    Box(
        Modifier
            .fillMaxWidth()
            .background(Brush.verticalGradient(listOf(colors.header, colors.headerDeep)))
            .statusBarsPadding()
            .padding(horizontal = MsdSpacing.gutter, vertical = 16.dp),
    ) {
        Column {
            Text(title, style = MaterialTheme.typography.titleLarge, color = colors.headerText)
            if (subtitle != null) {
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = colors.headerMuted)
            }
        }
    }
}

@Composable
private fun AcademicsTab(child: ChildProfile) {
    val colors = MsdThemeTokens.colors
    DetailHeader("Academics", "${child.name} · ${child.classSection} (demo)")
    ContentSheet {
        MsdCard {
            Row(verticalAlignment = Alignment.CenterVertically) {
                MsdAttendanceRing(child.attendancePercent)
                Spacer(Modifier.width(16.dp))
                Column {
                    Text("Attendance this term", style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
                    Spacer(Modifier.height(6.dp))
                    Text("Present: ${child.presentDays} days", style = MaterialTheme.typography.bodyMedium, color = colors.successText)
                    Text("Absent: ${child.absentDays} days", style = MaterialTheme.typography.bodyMedium, color = colors.error)
                    Text("Approved leave: ${child.leaveDays} days", style = MaterialTheme.typography.bodyMedium, color = colors.warningText)
                    Text(
                        "Out of ${child.eligibleDays} eligible school days (demo).",
                        style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                    )
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Homework")
                child.homework.forEach { hw ->
                    MsdListRow(
                        title = "${hw.subject} — ${hw.title}",
                        subtitle = hw.dueLabel,
                        icon = Icons.AutoMirrored.Outlined.Assignment,
                        pill = hw.status to when (hw.status) {
                            "Pending" -> PillTone.Warning
                            "Submitted" -> PillTone.Info
                            else -> PillTone.Success
                        },
                    )
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Today's timetable")
                DemoData.studentTimetable.forEach { p ->
                    MsdListRow(
                        title = "${p.label} · ${p.subject}",
                        subtitle = "${p.time} · ${p.detail}",
                        icon = Icons.Outlined.Schedule,
                    )
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle(child.examName)
                Text(
                    "Overall ${"%.1f".format(child.resultPercent)}% · Grade ${child.overallGrade}",
                    style = MaterialTheme.typography.titleMedium, color = colors.accentText,
                )
                Spacer(Modifier.height(8.dp))
                child.subjects.forEach { s ->
                    MsdListRow(
                        title = s.subject,
                        trailingText = "${s.marks} / ${s.maxMarks}",
                        pill = s.grade to PillTone.Accent,
                    )
                }
                Text(
                    "Demo marks. In the full app, only results published by the school appear here.",
                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                )
            }
        }
    }
}

@Composable
private fun FeesTab(child: ChildProfile, isParent: Boolean) {
    val colors = MsdThemeTokens.colors
    DetailHeader("Fees", "${child.name} · ${child.classSection} · ${DemoData.termLabel}")
    ContentSheet {
        MsdCard {
            Column {
                Text("Total due", style = MaterialTheme.typography.bodyMedium, color = colors.textSecondary)
                Text(rupees(child.totalDueRupees), style = MaterialTheme.typography.displayMedium, color = colors.textPrimary)
                Spacer(Modifier.height(4.dp))
                Text(
                    "Billed ${rupees(child.totalBilledRupees)} · Paid ${rupees(child.totalPaidRupees)} (demo amounts)",
                    style = MaterialTheme.typography.bodySmall, color = colors.textMuted,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Fee details")
                child.feeItems.forEach { item ->
                    MsdListRow(
                        title = item.name,
                        subtitle = rupees(item.amountRupees),
                        icon = Icons.Outlined.AccountBalanceWallet,
                        pill = if (item.paid) "Paid" to PillTone.Success else "Pending" to PillTone.Warning,
                    )
                }
            }
        }
        Spacer(Modifier.height(16.dp))
        if (isParent) {
            MsdPrimaryButton(
                text = "Pay online — not enabled in demo",
                onClick = {},
                enabled = false,
            )
            Spacer(Modifier.height(8.dp))
            Text(
                "Online payment switches on only after the school approves a payment gateway and settlement account. " +
                    "In the full app, payment confirmation comes from the school's verified ledger — never from a redirect screen.",
                style = MaterialTheme.typography.bodySmall, color = colors.textSecondary,
            )
        } else {
            MsdCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.Lock, contentDescription = null, tint = colors.accentText, modifier = Modifier.size(22.dp))
                    Spacer(Modifier.width(10.dp))
                    Text(
                        "Student view is read-only. Fee payment is available to parents/guardians in the full app.",
                        style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary,
                    )
                }
            }
        }
    }
}

@Composable
private fun TeacherClassesTab(onDemoAction: (String) -> Unit) {
    DetailHeader("My classes", "${DemoData.teacherName} · ${DemoData.teacherSubject} (demo)")
    ContentSheet {
        DemoData.teacherClasses.forEach { c ->
            MsdCard(onClick = {
                onDemoAction("Class roster for ${c.classSection} opens in the full app, limited to classes assigned to you by the school. This demo shows summary data only.")
            }) {
                Column {
                    MsdListRow(
                        title = "${c.classSection} · ${c.subject}",
                        subtitle = "${c.students} students (demo roster)",
                        icon = Icons.Outlined.Groups,
                        pill = "Attendance ${c.attendanceStatus}" to
                            if (c.attendanceStatus == "Submitted") PillTone.Success else PillTone.Warning,
                        showChevron = true,
                    )
                }
            }
            Spacer(Modifier.height(12.dp))
        }
        MsdCard {
            Column {
                MsdSectionTitle("Today's timetable")
                DemoData.teacherTimetable.forEach { p ->
                    MsdListRow(
                        title = "${p.label} · ${p.subject}",
                        subtitle = "${p.time} · ${p.detail}",
                        icon = Icons.Outlined.Schedule,
                    )
                }
            }
        }
    }
}

@Composable
private fun TeacherTasksTab(onDemoAction: (String) -> Unit) {
    DetailHeader("Tasks", "Today's classroom work (demo)")
    ContentSheet {
        MsdCard {
            Column {
                MsdSectionTitle("Attendance to submit")
                DemoData.teacherClasses.filter { it.attendanceStatus == "Pending" }.forEach { c ->
                    MsdListRow(
                        title = "${c.classSection} · ${c.subject}",
                        subtitle = "${c.students} students · not marked yet",
                        icon = Icons.Outlined.CheckCircle,
                        pill = "Pending" to PillTone.Warning,
                        showChevron = true,
                        onClick = {
                            onDemoAction("Taking attendance is not active in this demo. In the full app you would mark Present/Absent/Late/Leave here, review, and submit — parents then see the official record.")
                        },
                    )
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Grading queue")
                MsdListRow(
                    title = "${DemoData.teacherGradingPending} submissions awaiting review",
                    subtitle = "Mathematics · VIII – A and VIII – B (demo)",
                    icon = Icons.AutoMirrored.Outlined.Assignment,
                    pill = "Demo" to PillTone.Accent,
                    showChevron = true,
                    onClick = {
                        onDemoAction("Submission review is not active in this demo. In the full app, feedback reaches students only after you release it.")
                    },
                )
                MsdListRow(
                    title = "Create homework",
                    subtitle = "Draft, preview audience, then publish",
                    icon = Icons.AutoMirrored.Outlined.EventNote,
                    pill = "Demo" to PillTone.Accent,
                    showChevron = true,
                    onClick = {
                        onDemoAction("Creating homework is not active in this demo. In the full app, published homework notifies the assigned students and their parents.")
                    },
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        NoticesCard()
    }
}

@Composable
private fun MoreTab(
    role: Role,
    child: ChildProfile,
    themeMode: ThemeMode,
    onThemeMode: (ThemeMode) -> Unit,
    reduceMotion: Boolean,
    onReduceMotion: (Boolean) -> Unit,
    glassEnabled: Boolean,
    onGlassEnabled: (Boolean) -> Unit,
    onSwitchRole: () -> Unit,
    onSignOut: () -> Unit,
) {
    val colors = MsdThemeTokens.colors
    val (name, context) = when (role) {
        Role.Student -> DemoData.student.name to "${DemoData.student.classSection} · Adm. ${DemoData.student.admissionId}"
        Role.Parent -> DemoData.parentName to "Parent · viewing ${child.name}"
        Role.Teacher -> DemoData.teacherName to "${DemoData.teacherSubject} Teacher · ${DemoData.teacherId}"
    }
    HomeHeader(name, context)
    ContentSheet {
        MsdDemoBadge()
        Spacer(Modifier.height(14.dp))
        MsdCard {
            Column {
                MsdSectionTitle("Appearance")
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    MsdChip("System", themeMode == ThemeMode.System, { onThemeMode(ThemeMode.System) })
                    MsdChip("Light", themeMode == ThemeMode.Light, { onThemeMode(ThemeMode.Light) })
                    MsdChip("Dark", themeMode == ThemeMode.Dark, { onThemeMode(ThemeMode.Dark) })
                }
                Spacer(Modifier.height(8.dp))
                SettingSwitchRow(
                    icon = Icons.Outlined.DarkMode,
                    title = "Reduce motion",
                    subtitle = "Calmer transitions, no spring bounce",
                    checked = reduceMotion,
                    onChecked = onReduceMotion,
                )
                SettingSwitchRow(
                    icon = Icons.Outlined.Visibility,
                    title = "Glass navigation",
                    subtitle = "Off = solid navigation bar (reduced effects)",
                    checked = glassEnabled,
                    onChecked = onGlassEnabled,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdCard {
            Column {
                MsdSectionTitle("About this demo")
                Spacer(Modifier.height(6.dp))
                Text(
                    "This is a demo slice of the MSD Public School Portal for school review. " +
                        "All names, classes, marks and amounts are synthetic. There is no backend, " +
                        "no real sign-in, and no payment in this build. The full app connects students, " +
                        "parents and teachers to records authorised by the school office.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = colors.textSecondary,
                )
                Spacer(Modifier.height(10.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    SchoolLogoTile(48)
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text(DemoData.schoolName, style = MaterialTheme.typography.titleSmall, color = colors.textPrimary)
                        Text("${DemoData.schoolPlace}, ${DemoData.schoolRegion}", style = MaterialTheme.typography.bodySmall, color = colors.textSecondary)
                    }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        MsdSecondaryButton("Switch role (demo)", onClick = onSwitchRole)
        Spacer(Modifier.height(10.dp))
        Box(
            Modifier
                .fillMaxWidth()
                .heightIn(min = 52.dp)
                .clip(RoundedCornerShape(MsdRadius.button))
                .border(1.dp, colors.error.copy(alpha = 0.6f), RoundedCornerShape(MsdRadius.button))
                .background(colors.errorSurface)
                .clickable(onClick = onSignOut)
                .padding(14.dp),
            contentAlignment = Alignment.Center,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.AutoMirrored.Outlined.Logout, contentDescription = null, tint = colors.error, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
                Text("Sign out (demo)", style = MaterialTheme.typography.labelLarge, color = colors.error)
            }
        }
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Outlined.SwapHoriz, contentDescription = null, tint = colors.textMuted, modifier = Modifier.size(16.dp))
            Spacer(Modifier.width(6.dp))
            Text(
                "Version 0.1.0-demo · ${DemoData.termLabel}",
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
