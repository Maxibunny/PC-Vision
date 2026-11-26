package com.example.pc_vision.ui.screens

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.example.pc_vision.network.*
import com.example.pc_vision.network.dto.MethodDto
import com.google.gson.JsonElement
import com.google.gson.JsonPrimitive
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import retrofit2.HttpException

/** S24 workspace and two independent pages: result and history. Server owns durable state. */
@Composable
internal fun ServerProjectsScreen(selectedImage: Uri?, catalog: List<MethodDto>, onBack: () -> Unit) {
    val context = LocalContext.current
    val api = RetrofitInstance.pipelineApi
    val scope = rememberCoroutineScope()
    var tokenText by remember { mutableStateOf("") }
    var token by remember { mutableStateOf<String?>(null) }
    var page by rememberSaveable { mutableStateOf("projects") }
    var projectId by rememberSaveable { mutableStateOf<String?>(null) }
    var runId by rememberSaveable { mutableStateOf<String?>(null) }
    var viewedId by rememberSaveable { mutableStateOf<String?>(null) }
    var projects by remember { mutableStateOf(emptyList<PhotoProjectDto>()) }
    var project by remember { mutableStateOf<PhotoProjectDto?>(null) }
    var runs by remember { mutableStateOf(emptyList<PipelineRunDto>()) }
    var busy by remember { mutableStateOf(false) }
    var notice by remember { mutableStateOf("") }
    var revision by remember { mutableIntStateOf(0) }
    var source by remember { mutableStateOf(selectedImage) }
    var title by rememberSaveable { mutableStateOf("Новый проект") }
    var query by rememberSaveable { mutableStateOf("") }
    var methodId by rememberSaveable { mutableStateOf("") }
    var values by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    var draft by remember { mutableStateOf(emptyList<PipelineMethodDto>()) }
    var before by rememberSaveable { mutableStateOf(false) }
    var exportTarget by remember { mutableStateOf<Pair<String, ProjectVersionDto>?>(null) }
    val activeProject = project?.takeIf { it.id == projectId }
    val versions = activeProject?.versions.orEmpty()
    val selectedRun = runs.firstOrNull { it.id == runId && it.projectId == projectId }
    val viewed = versions.firstOrNull { it.id == viewedId }
        ?: if (runId != null) versions.firstOrNull { it.id == selectedRun?.resultVersionId }
        else versions.firstOrNull { it.id == activeProject?.currentVersionId }
    val method = catalog.firstOrNull { it.methodId == methodId }
    val safeMethods = catalog.filter { "REFERENCE_IMAGE" !in it.inputTypes }
    fun action(block: suspend () -> Unit) {
        if (busy) return
        busy = true
        notice = ""
        scope.launch {
            try { block(); revision++ }
            catch (e: CancellationException) { throw e }
            catch (e: Exception) { notice = projectError(e) }
            finally { busy = false }
        }
    }
    fun openProject(id: String) {
        projectId = id; project = null; runs = emptyList(); runId = null; viewedId = null
        draft = emptyList(); methodId = ""; query = ""; page = "workspace"; before = false; notice = ""
    }
    fun showResult(id: String?, run: String? = null) {
        viewedId = id; runId = run; before = false; page = "result"
    }
    fun goBack() {
        if (page == "projects") onBack()
        else if (page == "workspace") {
            projectId = null; project = null; runs = emptyList(); draft = emptyList(); page = "projects"
        } else page = "workspace"
    }
    BackHandler(enabled = true) { if (!busy) goBack() }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri -> if (uri != null) source = uri }
    val exporter = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val target = exportTarget
        exportTarget = null
        if (uri != null && target != null) action {
            exportServerVersion(context, api, target.first, target.second, uri, token)
            notice = "Файл сохранён без перекодирования"
        }
    }
    LaunchedEffect(projectId, token, revision, busy) {
        if (busy) return@LaunchedEffect
        val id = projectId
        try {
            if (id == null) projects = api.projects(token).projects
            else {
                do {
                    val freshRuns = api.runs(id, token).runs
                    val fresh = api.project(id, token)
                    runs = freshRuns; project = fresh
                    if (freshRuns.none { it.status == "planned" || it.status == "running" }) break
                    delay(1200)
                } while (true)
            }
        } catch (e: CancellationException) { throw e }
          catch (e: Exception) { notice = projectError(e) }
    }
    LaunchedEffect(methodId) {
        values = catalog.firstOrNull { it.methodId == methodId }?.parameters?.associate { it.key to it.defaultText }.orEmpty()
    }
    fun activate(versionId: String) {
        val id = projectId ?: return
        action { api.activate(id, ActivateVersionDto(versionId), token); notice = "Активная версия изменена" }
    }
    fun start(steps: List<PipelineMethodDto>, base: String, prompt: String = "", backend: String = "mcp") {
        val id = projectId ?: return
        action {
            val run = api.startRun(id, StartPipelineDto(base, steps, prompt, backend), token)
            runs = listOf(run) + runs.filterNot { it.id == run.id }
            draft = emptyList(); runId = run.id; viewedId = null; page = "result"; before = false
        }
    }
    LazyColumn(modifier = Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding(),
        contentPadding = PaddingValues(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                TextButton(onClick = { goBack() }, enabled = !busy) { Text("Назад") }
                Text(when (page) { "projects" -> "Проекты"; "workspace" -> "Редактор цепочки"; "result" -> "Результат"; else -> "История" },
                    style = MaterialTheme.typography.headlineSmall, modifier = Modifier.weight(1f))
                TextButton(onClick = { revision++ }, enabled = !busy) { Text("Обновить") }
            }
            if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (notice.isNotBlank()) Text(notice, style = MaterialTheme.typography.bodyMedium)
        }
        if (page == "projects") {
            item {
                OutlinedTextField(tokenText, { tokenText = it }, label = { Text("Токен сервера (если настроен)") },
                    visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth())
                TextButton(onClick = { token = tokenText.trim().takeIf { it.isNotEmpty() }; projects = emptyList(); revision++ }, enabled = !busy) { Text("Подключиться") }
                OutlinedTextField(title, { title = it.take(120) }, label = { Text("Название проекта") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                OutlinedButton(onClick = { picker.launch("image/*") }, enabled = !busy, modifier = Modifier.fillMaxWidth()) { Text(if (source != null) "Выбрать другое фото" else "Выбрать фото") }
                Button(onClick = { source?.let { uri -> action { val new = uploadServerProject(context, api, uri, title, token); openProject(new.id); project = new } } },
                    enabled = source != null && !busy, modifier = Modifier.fillMaxWidth()) { Text("Создать проект") }
            }
            items(projects, key = { it.id }) { item ->
                OutlinedCard(onClick = { openProject(item.id) }, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp)) { Text(item.title, style = MaterialTheme.typography.titleMedium); Text("Открыть версии и запуски") }
                }
            }
        } else if (activeProject == null) {
            item { Text("Загрузка проекта. Если сервер недоступен, вернитесь назад или обновите.") }
        } else if (page == "workspace") {
            item {
                Text(activeProject.title, style = MaterialTheme.typography.titleLarge)
                versions.firstOrNull { it.id == activeProject.currentVersionId }?.let { v ->
                    ServerPreview(api, activeProject.id, v.id, token, 512, Modifier.fillMaxWidth().height(200.dp))
                    Text("Активная версия: ${v.width} × ${v.height} · ${v.methodId}")
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { showResult(activeProject.currentVersionId) }, modifier = Modifier.weight(1f)) { Text("Результат") }
                    OutlinedButton(onClick = { page = "history" }, modifier = Modifier.weight(1f)) { Text("История") }
                }
                Text("Цепочка MCP · ${draft.size}/8", style = MaterialTheme.typography.titleMedium)
                draft.forEachIndexed { i, entry ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("${i + 1}. ${catalog.firstOrNull { it.methodId == entry.methodId }?.nameRu ?: entry.methodId}", Modifier.weight(1f))
                        TextButton(onClick = { draft = draft.toMutableList().also { it.removeAt(i) } }, enabled = !busy) { Text("Удалить") }
                    }
                }
                Button(onClick = { activeProject.currentVersionId?.let { start(draft, it) } },
                    enabled = !busy && draft.isNotEmpty() && activeProject.currentVersionId != null, modifier = Modifier.fillMaxWidth()) { Text("Выполнить через MCP") }
                OutlinedTextField(query, { query = it; methodId = "" }, label = { Text("Найти CV-метод") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                if (catalog.isEmpty()) Text("Каталог не загружен. Проверьте Django на главном экране.")
            }
            if (method == null) {
                items(safeMethods.filter { query.isBlank() || "${it.nameRu} ${it.methodId} ${it.category}".contains(query, true) }, key = { it.methodId }) { m ->
                    OutlinedCard(onClick = { methodId = m.methodId; values = m.parameters.associate { it.key to it.defaultText } }, enabled = !busy && draft.size < 8, modifier = Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp)) { Text(m.nameRu); Text(m.descriptionRu, style = MaterialTheme.typography.bodySmall) }
                    }
                }
            } else {
                item {
                    Text(method.nameRu, style = MaterialTheme.typography.titleMedium)
                    MethodParameterEditor(method, values, busy, { key, value -> values = values + (key to value) })
                    val errors = formErrors(method, values)
                    errors.forEach { Text(it, color = MaterialTheme.colorScheme.error) }
                    Button(onClick = {
                        draft = draft + PipelineMethodDto(method.methodId, method.parameters.associate { p ->
                            val text = values[p.key] ?: p.defaultText
                            val value: JsonElement = when (p.type) {
                                "float" -> JsonPrimitive(text.replace(',', '.').toDouble())
                                "integer" -> JsonPrimitive(text.replace(',', '.').toDouble().toLong())
                                "boolean" -> JsonPrimitive(text == "true")
                                else -> JsonPrimitive(text)
                            }; p.key to value
                        }); methodId = ""; query = ""
                    }, enabled = !busy && draft.size < 8 && errors.isEmpty(), modifier = Modifier.fillMaxWidth()) { Text("Добавить шаг") }
                    TextButton(onClick = { methodId = "" }) { Text("Выбрать другой метод") }
                }
            }
        } else if (page == "result") {
            item {
                Text(activeProject.title, style = MaterialTheme.typography.titleLarge)
                selectedRun?.let { run ->
                    Text("${run.executionBackend ?: "local"} · ${runStatus(run.status)} · ${run.completedSteps}/${run.totalSteps}")
                    if (run.status in listOf("planned", "running")) {
                        LinearProgressIndicator(Modifier.fillMaxWidth())
                        Text("После каждого шага сохраняется версия. Можно вернуться в историю.")
                        OutlinedButton(onClick = { action { val updated = api.cancel(activeProject.id, run.id, token); runs = runs.map { if (it.id == updated.id) updated else it } } }, enabled = !busy) { Text("Отменить цепочку") }
                    }
                    if (run.error.isNotBlank()) Text(run.error, color = MaterialTheme.colorScheme.error)
                    if (run.status == "done" && !run.activated) Text("Итог сохранён в отдельной ветке, активная версия не была заменена.")
                }
                if (viewed != null) {
                    val comparison = versions.firstOrNull { it.id == (selectedRun?.baseVersionId ?: viewed.parentVersionId) }
                    val displayed = if (before && comparison != null) comparison else viewed
                    ServerPreview(api, activeProject.id, displayed.id, token, 1600, Modifier.fillMaxWidth().height(320.dp))
                    Text("${displayed.width} × ${displayed.height} · ${if (before && comparison != null) "До" else if (selectedRun?.status in listOf("planned", "running", "failed", "cancelled")) "Промежуточная версия" else "Выбранная версия"}")
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(selected = before, onClick = { before = true }, enabled = comparison != null, label = { Text("До") })
                        FilterChip(selected = !before, onClick = { before = false }, label = { Text("После") })
                    }
                    Button(onClick = { activate(viewed.id) }, enabled = !busy && viewed.id != activeProject.currentVersionId, modifier = Modifier.fillMaxWidth()) { Text("Сделать активной") }
                    OutlinedButton(onClick = { exportTarget = activeProject.id to viewed; exporter.launch(versionFilename(viewed)) }, enabled = !busy, modifier = Modifier.fillMaxWidth()) { Text("Сохранить выбранную версию") }
                    comparison?.let { parent -> TextButton(onClick = { activate(parent.id); showResult(parent.id) }, enabled = !busy) { Text("Вернуться к исходной версии сравнения") } }
                } else Text("Результат ещё не сохранён")
                OutlinedButton(onClick = { page = "history" }, modifier = Modifier.fillMaxWidth()) { Text("Открыть историю редактирования") }
            }
        } else {
            item { Text("Запуски обработки", style = MaterialTheme.typography.titleLarge) }
            items(runs, key = { "run-${it.id}" }) { run ->
                OutlinedCard(modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("${runStatus(run.status)} · ${run.executionBackend ?: "local"} · ${run.completedSteps}/${run.totalSteps}", style = MaterialTheme.typography.titleMedium)
                        if (run.prompt.isNotBlank()) Text(run.prompt)
                        run.plan.forEachIndexed { i, plan ->
                            val step = run.steps.firstOrNull { it.position == i }
                            Text("${i + 1}. ${catalog.firstOrNull { it.methodId == plan.methodId }?.nameRu ?: plan.methodId} · ${runStatus(step?.status ?: "planned")}")
                            Text((step?.parameters ?: plan.parameters).entries.joinToString(" · ") { "${it.key}=${it.value}" }.ifBlank { "Без параметров" }, style = MaterialTheme.typography.bodySmall)
                            step?.executionTrace?.get("tool")?.let { Text("MCP: ${it.asString}", style = MaterialTheme.typography.labelSmall) }
                            step?.outputVersion?.let { v ->
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    ServerPreview(api, activeProject.id, v.id, token, 256, Modifier.size(84.dp))
                                    Column(Modifier.weight(1f)) { Text("${v.width} × ${v.height} · ${v.durationMs} мс"); TextButton(onClick = { showResult(v.id, run.id) }) { Text("Открыть") } }
                                }
                            }
                        }
                        TextButton(onClick = { showResult(run.resultVersionId, run.id) }) { Text("Результат / статус") }
                        TextButton(onClick = { start(run.plan, run.baseVersionId, run.prompt, run.executionBackend ?: "local") }, enabled = !busy && run.status !in listOf("planned", "running")) { Text("Повторить от той же версии") }
                    }
                }
            }
            item { Text("Все версии · ветвление", style = MaterialTheme.typography.titleLarge) }
            items(versions, key = { "version-${it.id}" }) { v ->
                OutlinedCard(modifier = Modifier.fillMaxWidth()) {
                    Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        ServerPreview(api, activeProject.id, v.id, token, 256, Modifier.size(84.dp))
                        Column(Modifier.weight(1f)) {
                            Text(if (v.id == activeProject.currentVersionId) "Активная · ${v.methodId}" else v.methodId)
                            Text("${v.id.take(8)} ← ${v.parentVersionId?.take(8) ?: "оригинал"}")
                            Text("${v.width} × ${v.height} · ${v.durationMs} мс")
                            TextButton(onClick = { showResult(v.id) }) { Text("Открыть") }
                            TextButton(onClick = { activate(v.id) }, enabled = !busy && v.id != activeProject.currentVersionId) { Text("Выбрать версию") }
                        }
                    }
                }
            }
        }
    }
}

private fun runStatus(status: String) = when (status) {
    "planned" -> "В очереди"; "running" -> "Выполняется"; "done" -> "Готово"; "failed" -> "Ошибка"; "cancelled" -> "Отменено"; else -> status
}
private fun projectError(e: Exception): String = if (e is HttpException) {
    when (e.code()) { 403 -> "Доступ запрещён. Проверьте токен проекта."; 409 -> "Очередь занята или проект изменён."; 400, 422 -> "Сервер отклонил запрос. Проверьте метод и изображение."; else -> "HTTP ${e.code()}: проверьте сервер" }
} else "Операция не выполнена. Проверьте подключение и параметры."

@Composable
private fun ServerPreview(api: ProjectPipelineApi, projectId: String, versionId: String,
                          token: String?, size: Int, modifier: Modifier) {
    val image by produceState<Bitmap?>(null, projectId, versionId, token, size) {
        value = null
        try {
            value = withContext(Dispatchers.IO) {
                api.image(projectId, versionId, token, size).use { response ->
                    response.byteStream().use { BitmapFactory.decodeStream(it) }
                }
            }
        } catch (e: CancellationException) { throw e } catch (_: Exception) { value = null }
    }
    Surface(modifier = modifier, color = MaterialTheme.colorScheme.surfaceVariant) {
        val bitmap = image
        if (bitmap != null) Image(bitmap.asImageBitmap(), contentDescription = "Версия изображения", contentScale = ContentScale.Fit)
        else Box(contentAlignment = Alignment.Center) { Text("Нет превью", style = MaterialTheme.typography.bodySmall) }
    }
}
