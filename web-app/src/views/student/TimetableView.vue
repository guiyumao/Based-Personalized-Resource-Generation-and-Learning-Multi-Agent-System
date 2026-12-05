<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import WeeklyScheduleGrid from '../../components/WeeklyScheduleGrid.vue'

import {
  teacherApi,
  type ApiEnvelope,
  type StudentSchedule,
  type StudentScheduleEntry,
  type PersonalSchedule,
  type ScheduleImportPreview,
  type ScheduleImportRow,
  type AcademicProfile,
  type JwSchoolItem,
  type JwAccount,
  type JwCaptcha,
  type JwSchoolPortalResult,
} from '../../api'

const router = useRouter()
const loading = ref(false)
const schedule = ref<StudentSchedule | null>(null)
const weekStart = ref('')
const loadError = ref('')
const dialog = ref(false)
const selectedLesson = ref<StudentScheduleEntry | null>(null)
const managing = ref(false)
const saving = ref(false)
const form = ref<PersonalSchedule>({} as PersonalSchedule)
let requestVersion = 0

const importDialog = ref(false)
const importFileInput = ref<HTMLInputElement | null>(null)
const importFileDragging = ref(false)
const pendingGridPdf = ref<File | null>(null)
const gridPeriodTimes = ref<Record<number, [string, string]>>({})
const defaultGridPeriodTimes: Readonly<Partial<Record<number, readonly [string, string]>>> = {
  1: ['08:00', '08:40'],
  2: ['08:45', '09:25'],
  3: ['09:50', '10:30'],
  4: ['10:35', '11:15'],
  5: ['11:20', '12:00'],
  6: ['14:30', '15:10'],
  7: ['15:15', '15:55'],
  8: ['16:10', '16:50'],
  9: ['16:55', '17:35'],
  10: ['17:40', '18:20'],
  11: ['19:30', '20:10'],
  12: ['20:15', '20:55'],
  13: ['21:00', '21:40'],
}
const importFileName = ref('')
const importSemesterStart = ref('')
const importPreview = ref<ScheduleImportPreview | null>(null)
const importMode = ref<'append' | 'replace'>('append')
const parsing = ref(false)
const importing = ref(false)

const plusMenu = ref(false)
const semesterDialog = ref(false)
const semesterYear = ref(new Date().getFullYear())
const semesterTerm = ref<1 | 2>(1)
const scanDialog = ref(false)
const scanText = ref('')
const scanFileInput = ref<HTMLInputElement | null>(null)
const academic = ref<AcademicProfile | null>(null)

// 教务系统账号对接：学校从后台目录检索，教务地址由服务端按校解析
const importTab = ref<'jw' | 'file'>('file')
const jwSchoolOptions = ref<JwSchoolItem[]>([])
const schoolSearching = ref(false)
const jwAccounts = ref<JwAccount[]>([])
const jwSchoolCode = ref('')
const jwAccountInput = ref('')
const jwPassword = ref('')
const jwCaptchaText = ref('')
const jwCaptcha = ref<JwCaptcha | null>(null)
const binding = ref(false)
const jwSyncing = ref(false)
const jwError = ref('')

// 本校教务系统跳转（地址来自后台目录）
const schoolPortal = ref<JwSchoolPortalResult | null>(null)
const portalLoading = ref(false)
const requestingSchool = ref(false)

function errorMessage(error: any, fallback: string) {
  const detail = error?.response?.data?.detail
  if (Array.isArray(detail)) return detail.map(item => item.msg || '').filter(Boolean).join('；') || fallback
  return typeof detail === 'string' ? detail : fallback
}

function openNew(classId: number | null = null) {
  form.value = {
    topic: schedule.value?.classrooms.find(c => c.class_id === classId)?.class_name || '',
    class_id: classId, source_session_id: null, source_date: null, hidden: false,
    weekday: 1, start_time: '09:00', end_time: '10:00',
    week_start: weekStart.value, week_end: schedule.value?.week_end || weekStart.value,
    location: '', mode: 'offline',
  }
  dialog.value = true
}

function editEntry(entry: StudentScheduleEntry) {
  if (entry.personal_id) {
    const own = schedule.value?.personal.find(p => p.id === entry.personal_id)
    if (!own) return
    form.value = { ...own }
  } else {
    form.value = {
      topic: entry.topic, class_id: entry.class_id, source_session_id: entry.session_id,
      source_date: entry.source_date || entry.date, hidden: false,
      weekday: entry.weekday, start_time: entry.start_time, end_time: entry.end_time,
      week_start: entry.date, week_end: entry.date, location: entry.location, mode: entry.mode,
    }
  }
  dialog.value = true
}

function alignOverrideDate(value: string) {
  if (form.value.source_session_id && value) {
    form.value.week_end = value
    form.value.weekday = ((new Date(`${value}T00:00:00`).getDay() + 6) % 7) + 1
  }
}

async function saveEntry() {
  if (!form.value.topic?.trim() || !form.value.week_start || !form.value.week_end || !form.value.start_time || !form.value.end_time) {
    ElMessage.warning('请填写课程名称、日期和起止时间')
    return
  }
  saving.value = true
  try {
    const { id, ...payload } = form.value
    if (id) await teacherApi.put(`/learning/schedule/me/personal/${id}`, payload)
    else await teacherApi.post('/learning/schedule/me/personal', payload)
    dialog.value = false
    ElMessage.success('已保存到我的课程表')
    await refresh()
  } catch (error: any) {
    ElMessage.error(errorMessage(error, '保存失败，请检查日期和时间'))
  } finally { saving.value = false }
}

async function removePersonal(id?: number) {
  if (!id) return
  try {
    await ElMessageBox.confirm('删除这条个人安排？课堂课程的个人调整删除后将恢复教师安排。', '确认删除')
  } catch { return }
  try {
    await teacherApi.delete(`/learning/schedule/me/personal/${id}`)
    ElMessage.success('已删除个人安排')
    await refresh()
  } catch (error: any) { ElMessage.error(error?.response?.data?.detail || '删除失败') }
}

async function hideEntry(entry: StudentScheduleEntry) {
  if (entry.personal_id) return removePersonal(entry.personal_id)
  try { await ElMessageBox.confirm('仅从你本人的课程表隐藏本次课程，可在“管理个人安排”恢复。', '隐藏本次课程') }
  catch { return }
  editEntry(entry)
  form.value.hidden = true
  dialog.value = false
  await saveEntry()
}

function openImport() {
  plusMenu.value = false
  importTab.value = 'file'
  importDialog.value = true
  importFileName.value = ''
  importPreview.value = null
  pendingGridPdf.value = null
  gridPeriodTimes.value = {}
  importMode.value = 'append'
  importSemesterStart.value = semesterStartMonday.value
  jwError.value = ''
  loadJwContext()
}

function openManual() {
  plusMenu.value = false
  openNew()
}

function semesterInfo(anchor: string) {
  const [year, month] = anchor.split('-').map(Number)
  const autumn = month >= 9
  const startYear = autumn ? year : year - 1
  const term: 1 | 2 = autumn ? 1 : 2
  const firstDay = `${autumn ? year : year}-${autumn ? '09' : '02'}-01`
  return {
    startYear,
    term,
    label: `${startYear}-${startYear + 1} 第${term}学期`,
    monday: isoDate(mondayOf(new Date(`${firstDay}T00:00:00`))),
  }
}

const currentSemester = computed(() => semesterInfo(weekStart.value || schedule.value?.week_start || isoDate(new Date())))
const semesterLabel = computed(() => currentSemester.value.label)
const semesterStartMonday = computed(() => currentSemester.value.monday)
const weekIndex = computed(() => {
  const start = new Date(`${semesterStartMonday.value}T00:00:00`).getTime()
  const current = new Date(`${weekStart.value || isoDate(new Date())}T00:00:00`).getTime()
  return Math.max(1, Math.floor((current - start) / (7 * 86400000)) + 1)
})

function openSemester() {
  const info = currentSemester.value
  semesterYear.value = info.startYear
  semesterTerm.value = info.term
  semesterDialog.value = true
  plusMenu.value = false
}

function applySemester() {
  const firstDay = `${semesterYear.value}-${semesterTerm.value === 1 ? '09' : '02'}-01`
  weekStart.value = isoDate(mondayOf(new Date(`${firstDay}T00:00:00`)))
  semesterDialog.value = false
  refresh()
}

function openScan() {
  plusMenu.value = false
  scanText.value = ''
  importSemesterStart.value = semesterStartMonday.value
  scanDialog.value = true
}

async function decodeQrImage(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const Detector = (window as any).BarcodeDetector
  if (!Detector) {
    ElMessage.warning('当前浏览器不支持图片二维码识别，请将识别结果粘贴到下方')
    input.value = ''
    return
  }
  try {
    const detector = new Detector({ formats: ['qr_code'] })
    const bitmap = await createImageBitmap(file)
    const codes = await detector.detect(bitmap)
    if (codes.length) {
      scanText.value = codes[0].rawValue
      ElMessage.success('已识别二维码内容，请点击解析')
    } else ElMessage.warning('未识别到二维码，请手动粘贴课表文本')
  } catch {
    ElMessage.warning('二维码识别失败，请手动粘贴课表文本')
  } finally { input.value = '' }
}

function downloadTemplate() {
  const csv = '\uFEFF课程名称,星期,上课时间,教学周,地点,上课方式\n'
    + '高等数学,周一,08:00-09:30,1-16周,教三101,线下\n'
    + '数据结构,周三,14:00-15:30,1-16周,教二202,线上\n'
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = '个人课程表导入模板.csv'
  link.click()
  URL.revokeObjectURL(url)
}

async function submitParse(form: FormData, label: string, keepPreview = false) {
  parsing.value = true
  if (!keepPreview) {
    importPreview.value = null
    importFileName.value = ''
  }
  try {
    const params = importSemesterStart.value ? { semester_start: importSemesterStart.value } : undefined
    const { data } = await teacherApi.post<ApiEnvelope<ScheduleImportPreview>>(
      '/learning/schedule/me/import/parse', form, { params }
    )
    importPreview.value = data.data
    importFileName.value = label
    scanDialog.value = false
    importDialog.value = true
    if (data.data.required_periods?.length) {
      gridPeriodTimes.value = Object.fromEntries(
        data.data.required_periods.map(period => {
          const [start, end] = defaultGridPeriodTimes[period] ?? ['', '']
          return [period, [start, end]]
        }),
      )
    } else if (data.data.rows.length) ElMessage.success(`已识别 ${data.data.rows.length} 节课，请确认后导入`)
    else ElMessage.warning('没有识别到可导入的课程，请检查下方提示')
  } catch (error: any) {
    ElMessage.error(errorMessage(error, '课表解析失败，请检查文件格式与表头'))
  } finally { parsing.value = false }
}

async function parseSelectedImportFile(files: FileList | null | undefined) {
  if (!files?.length || parsing.value || importing.value || jwSyncing.value) return
  if (files.length !== 1) {
    ElMessage.warning('请一次拖入一个课表文件')
    return
  }
  const file = files[0]!
  if (/\.doc$/i.test(file.name)) {
    ElMessage.warning('请将旧版 Word 文件另存为 .docx 后再上传')
    return
  }
  if (!/\.(xlsx|xls|csv|docx|pdf)$/i.test(file.name)) {
    ElMessage.warning('请选择 XLSX、XLS、CSV、Word（.docx）或 PDF 格式的课表文件')
    return
  }
  if (file.size > 20 * 1024 * 1024) {
    ElMessage.warning('课表文件不能超过 20 MB')
    return
  }
  const form = new FormData()
  form.append('file', file)
  pendingGridPdf.value = /\.pdf$/i.test(file.name) ? file : null
  await submitParse(form, file.name)
}

async function previewGridPdf() {
  const file = pendingGridPdf.value
  if (!file || parsing.value) return
  const form = new FormData()
  form.append('file', file)
  form.append('period_times', JSON.stringify(gridPeriodTimes.value))
  await submitParse(form, file.name, true)
}

function parseImportFile(event: Event) {
  const input = event.target as HTMLInputElement
  void parseSelectedImportFile(input.files)
  input.value = ''
}

function dragImportFileOver(event: DragEvent) {
  const transfer = event.dataTransfer
  if (!transfer?.types.includes('Files')) return
  const ready = !parsing.value && !importing.value && !jwSyncing.value
  transfer.dropEffect = ready ? 'copy' : 'none'
  importFileDragging.value = ready
}

function dragImportFileLeave(event: DragEvent) {
  const zone = event.currentTarget as HTMLElement
  if (!(event.relatedTarget instanceof Node) || !zone.contains(event.relatedTarget)) {
    importFileDragging.value = false
  }
}

function dropImportFile(event: DragEvent) {
  importFileDragging.value = false
  void parseSelectedImportFile(event.dataTransfer?.files)
}

async function parseScanText() {
  if (!scanText.value.trim()) { ElMessage.warning('请先粘贴课表文本'); return }
  const form = new FormData()
  form.append('text', scanText.value.trim())
  await submitParse(form, '扫码/粘贴课表')
}

async function loadAcademic() {
  try {
    const { data } = await teacherApi.get<ApiEnvelope<AcademicProfile>>('/learning/profile/academic')
    academic.value = data.data
  } catch { /* optional context only */ }
}

async function searchJwSchools(keyword: string) {
  schoolSearching.value = true
  try {
    const { data } = await teacherApi.get<ApiEnvelope<JwSchoolItem[]>>('/learning/jw/schools', {
      params: { keyword, limit: 30 },
    })
    jwSchoolOptions.value = data.data
  } catch {
    jwSchoolOptions.value = []
  } finally {
    schoolSearching.value = false
  }
}

async function loadSchoolPortal(schoolCode?: string, school?: string) {
  portalLoading.value = true
  try {
    const params: Record<string, string> = {}
    if (schoolCode) params.school_code = schoolCode
    else if (school) params.school = school
    const { data } = await teacherApi.get<ApiEnvelope<JwSchoolPortalResult>>('/learning/jw/school-portal', { params })
    schoolPortal.value = data.data
  } catch {
    // optional context; the file import path stays available
  } finally {
    portalLoading.value = false
  }
}

async function requestSchoolOnboarding() {
  const name = schoolPortal.value?.school || academic.value?.school || ''
  if (!name) { ElMessage.warning('请先选择学校'); return }
  requestingSchool.value = true
  try {
    const { data } = await teacherApi.post<ApiEnvelope<{ code: string }>>('/learning/jw/schools/request', { school: name })
    ElMessage.success(data.message || '已提交收录申请')
    await loadSchoolPortal('', name)
  } catch (error: any) {
    ElMessage.error(errorMessage(error, '提交失败'))
  } finally { requestingSchool.value = false }
}

async function loadJwContext() {
  const school = academic.value?.school || ''
  if (school) void loadSchoolPortal('', school)
  else void loadSchoolPortal()
  try {
    const { data } = await teacherApi.get<ApiEnvelope<JwAccount[]>>('/learning/jw/accounts')
    jwAccounts.value = data.data
    const bound = boundAccount.value
    if (bound) {
      jwSchoolCode.value = bound.school_code || 'demo'
      jwAccountInput.value = bound.account_masked.replace(/\*/g, '')
    }
  } catch { /* populated on next open */ }
}

const selectedJwSchool = computed(() => jwSchoolOptions.value.find(item => item.code === jwSchoolCode.value))
const boundAccount = computed(() => jwAccounts.value.find(a =>
  jwSchoolCode.value === 'demo' ? a.provider === 'demo' : a.school_code === jwSchoolCode.value,
))
const bindingSelector = computed(() => jwSchoolCode.value === 'demo'
  ? { provider: 'demo' }
  : { school_code: jwSchoolCode.value })

async function onJwSchoolChange(code: string) {
  jwError.value = ''
  jwCaptcha.value = null
  jwCaptchaText.value = ''
  jwPassword.value = ''
  jwAccountInput.value = ''
  await loadSchoolPortal(code === 'demo' ? '' : code)
  const bound = boundAccount.value
  if (bound) jwAccountInput.value = bound.account_masked.replace(/\*/g, '')
}

async function refreshJwCaptcha() {
  try {
    const { data } = await teacherApi.post<ApiEnvelope<JwCaptcha>>('/learning/jw/captcha', bindingSelector.value)
    jwCaptcha.value = data.data
  } catch (error: any) {
    jwError.value = errorMessage(error, '验证码获取失败')
  }
}

async function bindJwAccount() {
  if (!jwSchoolCode.value) {
    jwError.value = '请先从学校目录中选择学校'
    return
  }
  if (!jwAccountInput.value.trim() || !jwPassword.value) {
    jwError.value = '请填写学号和密码'
    return
  }
  binding.value = true
  jwError.value = ''
  try {
    const { data } = await teacherApi.post<ApiEnvelope<JwAccount>>('/learning/jw/account', {
      ...bindingSelector.value,
      account: jwAccountInput.value.trim(),
      password: jwPassword.value,
      captcha: jwCaptchaText.value || undefined,
      session_token: jwCaptcha.value?.token,
    })
    const index = jwAccounts.value.findIndex(a => a.provider === data.data.provider)
    if (index >= 0) jwAccounts.value[index] = data.data
    else jwAccounts.value.push(data.data)
    jwPassword.value = ''
    jwCaptchaText.value = ''
    jwCaptcha.value = null
    ElMessage.success(data.message || '教务系统账号绑定成功')
  } catch (error: any) {
    jwError.value = errorMessage(error, '绑定失败，请检查学号/密码/验证码')
    if (jwCaptcha.value || jwSchoolCode.value === 'demo') void refreshJwCaptcha()
  } finally { binding.value = false }
}

async function unbindJwAccount() {
  const current = boundAccount.value
  try {
    await teacherApi.delete(`/learning/jw/account/${jwSchoolCode.value}`)
    jwAccounts.value = jwAccounts.value.filter(a => a !== current)
    jwAccountInput.value = ''
    jwPassword.value = ''
    jwCaptcha.value = null
    ElMessage.success('已解除绑定')
  } catch (error: any) {
    ElMessage.error(errorMessage(error, '解绑失败'))
  }
}

async function syncFromJw() {
  jwSyncing.value = true
  jwError.value = ''
  try {
    const { data } = await teacherApi.post<ApiEnvelope<ScheduleImportPreview>>('/learning/jw/sync', {
      ...bindingSelector.value,
      semester_start: importSemesterStart.value,
    })
    importPreview.value = data.data
    importFileName.value = `${selectedJwSchool.value?.name || boundAccount.value?.school || '教务系统'} 同步`
    if (data.data.rows.length) ElMessage.success(`已从教务系统拉取 ${data.data.rows.length} 节课，请确认后导入`)
    else ElMessage.warning('教务系统未返回可导入的课程')
  } catch (error: any) {
    jwError.value = errorMessage(error, '同步失败，请检查账号绑定或重新绑定')
  } finally { jwSyncing.value = false }
}

function removeImportRow(index: number) {
  importPreview.value?.rows.splice(index, 1)
}

async function commitImport() {
  const rows = importPreview.value?.rows || []
  if (!rows.length) return
  importing.value = true
  try {
    const payload = rows.map(({ source_row, ...row }: ScheduleImportRow) => row)
    const { data } = await teacherApi.post<ApiEnvelope<{ created: number; updated: number; skipped: number }>>(
      '/learning/schedule/me/import', { rows: payload, mode: importMode.value }
    )
    ElMessage.success(`导入完成：新增 ${data.data.created} 节${data.data.updated ? `，覆盖 ${data.data.updated} 节` : ''}${data.data.skipped ? `，跳过重复 ${data.data.skipped} 节` : ''}`)
    importDialog.value = false
    importPreview.value = null
    await refresh()
  } catch (error: any) {
    ElMessage.error(errorMessage(error, '导入失败，请检查课程数据'))
  } finally { importing.value = false }
}

const weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

function pad(value: number) {
  return String(value).padStart(2, '0')
}

function isoDate(date: Date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function mondayOf(date: Date) {
  const copy = new Date(date)
  const offset = (copy.getDay() + 6) % 7
  copy.setDate(copy.getDate() - offset)
  return copy
}

function shiftWeek(days: number) {
  const base = weekStart.value ? new Date(`${weekStart.value}T00:00:00`) : mondayOf(new Date())
  base.setDate(base.getDate() + days)
  weekStart.value = isoDate(base)
  refresh()
}

function currentWeek() {
  weekStart.value = isoDate(mondayOf(new Date()))
  refresh()
}

const weekDays = computed(() => {
  const start = weekStart.value ? new Date(`${weekStart.value}T00:00:00`) : mondayOf(new Date())
  return Array.from({ length: 7 }, (_, index) => {
    const day = new Date(start)
    day.setDate(start.getDate() + index)
    const key = isoDate(day)
    return {
      key,
      label: weekdays[index],
      dayLabel: `${day.getMonth() + 1}/${day.getDate()}`,
      isToday: key === (schedule.value?.today || isoDate(new Date())),
      entries: (schedule.value?.entries || []).filter((item) => item.date === key),
    }
  })
})

const todayEntries = computed(() => {
  const today = schedule.value?.today || isoDate(new Date())
  return (schedule.value?.entries || []).filter((item) => item.date === today)
})

const weekLabel = computed(() => {
  if (!schedule.value) return ''
  return `${schedule.value.week_start} 至 ${schedule.value.week_end}`
})

function statusLabel(entry: StudentScheduleEntry) {
  if (entry.source === 'personal') return '个人安排'
  if (entry.status === 'rescheduled') return '已调课'
  if (entry.status === 'makeup') return '补课'
  return ''
}

function statusType(entry: StudentScheduleEntry) {
  if (entry.status === 'rescheduled') return 'warning'
  if (entry.status === 'makeup') return 'success'
  return 'info'
}

async function refresh() {
  const version = ++requestVersion
  loading.value = true
  loadError.value = ''
  try {
    const params = weekStart.value ? { week_start: weekStart.value } : undefined
    const { data } = await teacherApi.get<ApiEnvelope<StudentSchedule>>('/learning/schedule/me', { params })
    if (version !== requestVersion) return
    schedule.value = data.data
    if (!weekStart.value) weekStart.value = data.data.week_start
  } catch (error: any) {
    if (version !== requestVersion) return
    loadError.value = error?.response?.data?.detail || '课程表加载失败'
    ElMessage.error(loadError.value)
  } finally {
    if (version === requestVersion) loading.value = false
  }
}

onMounted(() => {
  weekStart.value = isoDate(mondayOf(new Date()))
  refresh()
  loadAcademic()
  loadJwContext()
})
</script>

<template>
  <div class="timetable-page" v-loading="loading">
    <header class="timetable-hero">
      <div class="semester-head">
        <button class="week-title" @click="openSemester">第{{ weekIndex }}周 <span>▾</span></button>
        <p class="semester-label">{{ semesterLabel }}</p>
        <p class="hero-hint">已加入课堂自动同步；也可从教务系统导入课表，或添加仅自己可见的课程。</p>
      </div>
      <div class="hero-actions">
        <el-button text circle title="基础信息" @click="router.push('/student/profile/basic')">基</el-button>
        <el-button text circle title="扫码导课" @click="openScan">扫</el-button>
        <el-popover v-model:visible="plusMenu" trigger="click" placement="bottom-end" :width="278" popper-class="plus-popover">
          <template #reference>
            <button class="plus-button" title="添加">+</button>
          </template>
          <div class="plus-menu">
            <button @click="openSemester"><strong>切换学期</strong><small>{{ semesterLabel }}</small></button>
            <button @click="openImport"><strong>教务系统导课</strong><small>导入至{{ semesterLabel }}</small></button>
            <button @click="openManual"><strong>手动添课</strong><small>添加至{{ semesterLabel }}</small></button>
            <button @click="plusMenu = false; router.push('/student/classroom-plaza')"><strong>增课</strong><small>去课堂广场选课</small></button>
            <button @click="openScan"><strong>扫码导课</strong><small>识别二维码或粘贴课表文本</small></button>
            <button @click="plusMenu = false; router.push('/student/profile/basic')"><strong>基础信息</strong><small>{{ academic?.school || '设置学校 / 院系 / 入学年份' }}</small></button>
          </div>
        </el-popover>
      </div>
    </header>
    <div class="week-nav secondary">
      <el-button @click="shiftWeek(-7)">上一周</el-button>
      <el-button @click="currentWeek">本周</el-button>
      <el-button @click="shiftWeek(7)">下一周</el-button>
      <el-button @click="refresh">同步课程</el-button>
      <el-button @click="managing = true">管理个人安排</el-button>
    </div>

    <el-alert v-if="loadError" :title="loadError" type="error" :closable="false"><el-button @click="refresh">重试</el-button></el-alert>

    <article class="panel week-panel">
      <div class="panel-title">
        <h2>{{ weekLabel || '本周课表' }}</h2>
        <span class="legend">共 {{ schedule?.entries.length || 0 }} 节课</span>
      </div>
      <WeeklyScheduleGrid :days="weekDays" :periods="defaultGridPeriodTimes" @select="selectedLesson = $event" />
    </article>

    <article class="panel">
      <div class="panel-title"><h2>已自动导入的课堂（{{ schedule?.classrooms?.length || 0 }}）</h2><el-button link @click="router.push('/student/classroom')">我的课堂</el-button></div>
      <div v-for="room in schedule?.classrooms || []" :key="room.class_id" class="imported-class">
        <div><strong>{{ room.class_name }}</strong><p>{{ room.teacher_name }} · {{ room.scheduled ? '已有课程安排，可查看对应教学周' : '待安排：尚无上课时间，请补充或等待教师排课' }}</p></div>
        <el-button @click="openNew(room.class_id)">{{ room.scheduled ? '添加个人安排' : '安排上课时间' }}</el-button>
      </div>
      <el-empty v-if="schedule && !schedule.classrooms?.length" description="暂未加入课堂，也可以直接新增个人课程" />
    </article>

    <article class="panel">
      <div class="panel-title"><div><span class="eyebrow">TODAY</span><h2>今日课程</h2></div><el-button link @click="router.push('/student/classroom')">我的课堂</el-button></div>
      <div v-if="todayEntries.length" class="today-list">
        <div v-for="entry in todayEntries" :key="`${entry.session_id}-${entry.start_time}`" class="today-row">
          <strong>{{ entry.start_time }} - {{ entry.end_time }}</strong>
          <div><p>{{ entry.topic }}</p><small>{{ entry.class_name }} · {{ entry.teacher_name }} · {{ entry.location || '线上' }}</small></div>
          <el-tag :type="statusType(entry)" effect="light">{{ statusLabel(entry) || '正常' }}</el-tag>
        </div>
      </div>
      <el-empty v-else description="今天暂无课程，可在上方为待安排课堂补充上课时间" />
    </article>

    <el-dialog :model-value="!!selectedLesson" title="课程详情" width="min(430px, 94vw)" append-to-body @update:model-value="selectedLesson = null">
      <div v-if="selectedLesson" class="lesson-detail">
        <div class="lesson-detail-title">
          <h3>{{ selectedLesson.topic }}</h3>
          <el-tag v-if="statusLabel(selectedLesson)" :type="statusType(selectedLesson)">{{ statusLabel(selectedLesson) }}</el-tag>
        </div>
        <dl>
          <dt>时间</dt><dd>{{ selectedLesson.date }} · {{ selectedLesson.start_time }}–{{ selectedLesson.end_time }}</dd>
          <dt>地点</dt><dd>{{ selectedLesson.location || (selectedLesson.mode === 'online' ? '线上授课' : '地点待定') }}</dd>
          <template v-if="selectedLesson.class_name"><dt>课堂</dt><dd>{{ selectedLesson.class_name }}</dd></template>
          <template v-if="selectedLesson.teacher_name"><dt>教师</dt><dd>{{ selectedLesson.teacher_name }}</dd></template>
        </dl>
      </div>
      <template #footer>
        <template v-if="selectedLesson">
          <el-button type="danger" plain @click="hideEntry(selectedLesson); selectedLesson = null">{{ selectedLesson.personal_id ? '删除' : '隐藏本次' }}</el-button>
          <el-button type="primary" @click="editEntry(selectedLesson); selectedLesson = null">编辑</el-button>
        </template>
      </template>
    </el-dialog>
    <el-dialog v-model="dialog" :title="form.source_session_id ? '调整我的本次课程' : (form.id ? '编辑个人课程' : '新增个人课程')" width="min(560px, 94vw)" append-to-body>
      <el-form label-position="top" @submit.prevent="saveEntry">
        <el-form-item label="课程名称" required><el-input v-model="form.topic" maxlength="160" /></el-form-item>
        <el-form-item v-if="!form.source_session_id" label="关联课堂（可选）"><el-select v-model="form.class_id" clearable placeholder="独立个人课程" @clear="form.class_id = null"><el-option v-for="room in schedule?.classrooms || []" :key="room.class_id" :label="room.class_name" :value="room.class_id" /></el-select></el-form-item>
        <el-alert v-if="form.source_session_id" title="仅调整你本人的本次课程，不修改教师或其他同学的课表。" type="info" :closable="false" />
        <div class="form-pair">
          <el-form-item :label="form.source_session_id ? '上课日期' : '开始日期'" required><el-date-picker v-model="form.week_start" type="date" value-format="YYYY-MM-DD" @change="alignOverrideDate" /></el-form-item>
          <el-form-item v-if="!form.source_session_id" label="结束日期" required><el-date-picker v-model="form.week_end" type="date" value-format="YYYY-MM-DD" /></el-form-item>
        </div>
        <el-form-item v-if="!form.source_session_id" label="每周上课日"><el-select v-model="form.weekday"><el-option v-for="(name, index) in weekdays" :key="index" :label="name" :value="index + 1" /></el-select></el-form-item>
        <div class="form-pair">
          <el-form-item label="开始时间" required>
            <input v-model="form.start_time" class="course-time-input" type="time" aria-label="开始时间" required />
          </el-form-item>
          <el-form-item label="结束时间" required>
            <input v-model="form.end_time" class="course-time-input" type="time" aria-label="结束时间" required />
          </el-form-item>
        </div>
        <el-form-item label="地点"><el-input v-model="form.location" maxlength="160" /></el-form-item>
        <el-form-item label="上课方式"><el-radio-group v-model="form.mode"><el-radio value="offline">线下</el-radio><el-radio value="online">线上</el-radio></el-radio-group></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialog = false">取消</el-button><el-button type="primary" :loading="saving" @click="saveEntry">保存课程</el-button></template>
    </el-dialog>
    <el-dialog v-model="managing" title="管理个人安排" width="min(700px, 94vw)" append-to-body>
      <p>删除课堂课程的个人调整或隐藏记录，即可恢复教师安排。</p>
      <div v-for="item in schedule?.personal || []" :key="item.id" class="imported-class"><div><strong>{{ item.topic }}</strong><p>{{ item.hidden ? '已隐藏本次课堂课程' : `${weekdays[item.weekday - 1]} ${item.start_time}–${item.end_time}` }} · {{ item.week_start }} 至 {{ item.week_end }}</p></div><el-button type="danger" link @click="removePersonal(item.id)">{{ item.source_session_id ? '恢复教师安排' : '删除' }}</el-button></div>
      <el-empty v-if="!schedule?.personal?.length" description="暂无个人安排" />
    </el-dialog>
    <el-dialog v-model="importDialog" title="教务系统导课" width="min(900px, 96vw)" append-to-body>
      <p class="dialog-subtitle">导入至{{ semesterLabel }} · 仅影响你本人的课程表</p>
      <div class="import-setup shared">
        <el-form-item label="学期第一周（周一）">
          <el-date-picker v-model="importSemesterStart" type="date" value-format="YYYY-MM-DD" />
        </el-form-item>
      </div>

      <details class="portal-disclosure" open>
        <summary>本校教务系统（地址由后台按校检索）</summary>
      <div class="portal-card" v-loading="portalLoading">
        <div class="portal-head">
          <span class="portal-icon">🎓</span>
          <div class="portal-title">
            <strong>前往学校教务系统</strong>
            <small v-if="schoolPortal?.school">当前学校：{{ schoolPortal.school }}</small>
            <small v-else>选择学校后自动检索该校教务系统，无需填写网址</small>
          </div>
        </div>
        <template v-if="schoolPortal?.portal">
          <div class="portal-matched">
            <div class="portal-info">
              <strong>{{ schoolPortal.portal.system_name }}</strong>
              <span>{{ schoolPortal.portal.url }}</span>
              <small v-if="schoolPortal.portal.note">{{ schoolPortal.portal.note }}</small>
            </div>
            <el-button tag="a" type="primary" :href="schoolPortal.portal.url" target="_blank" rel="noopener noreferrer">前往教务系统 ↗</el-button>
          </div>
          <p class="portal-hint">{{ schoolPortal.hint }}</p>
          <div class="portal-steps">
            <span>① 在新标签页登录本校教务系统</span>
            <span>② 找到并导出个人课表</span>
            <span>③ 回到本页导入文件</span>
          </div>
        </template>
        <template v-else>
          <p class="portal-hint">{{ schoolPortal?.hint || '正在识别你的学校…' }}</p>
          <div class="portal-manual">
            <el-select
              v-model="jwSchoolCode"
              placeholder="搜索学校，自动检索教务系统"
              filterable
              remote
              clearable
              reserve-keyword
              :remote-method="searchJwSchools"
              :loading="schoolSearching"
              style="width: 260px"
              @change="(val: string) => onJwSchoolChange(val || '')"
            >
              <el-option v-for="item in jwSchoolOptions" :key="item.code" :label="item.province ? `${item.name}（${item.province}）` : item.name" :value="item.code" />
            </el-select>
            <el-button v-if="schoolPortal?.can_request && (schoolPortal.school || academic?.school)" :loading="requestingSchool" @click="requestSchoolOnboarding">申请收录本校教务系统</el-button>
          </div>
        </template>
        <el-button link type="primary" @click="router.push('/student/profile/basic'); importDialog = false">去填写基础信息 →</el-button>
      </div>
      </details>

      <el-tabs v-model="importTab" class="jw-tabs">
        <el-tab-pane label="账号同步" name="jw">
          <el-alert title="账号同步仅适用于平台已对接的教务系统。其他学校可直接导入课表文件。" type="info" :closable="false" />
          <div class="jw-setup">
            <el-form-item label="所在学校">
              <el-select
                v-model="jwSchoolCode"
                placeholder="搜索学校（全国院校目录）"
                filterable
                remote
                reserve-keyword
                :remote-method="searchJwSchools"
                :loading="schoolSearching"
                style="width:100%"
                @change="(val: string) => onJwSchoolChange(val || '')"
              >
                <el-option v-for="item in jwSchoolOptions" :key="item.code" :label="item.province ? `${item.name}（${item.province}·${item.status_label}）` : `${item.name}（${item.status_label}）`" :value="item.code" />
                <el-option label="演示教务系统（体验用）" value="demo" />
              </el-select>
            </el-form-item>
            <p v-if="jwSchoolCode === 'demo'" class="jw-hint">演示教务系统：无需学校账号，可直接体验同步与导入流程。</p>
            <p v-else-if="selectedJwSchool && !selectedJwSchool.sync_supported" class="jw-hint">该校教务系统暂不支持账号直连，请用上方「前往教务系统」跳转或文件导入。</p>
            <p v-else-if="selectedJwSchool" class="jw-hint">{{ selectedJwSchool.system_name || '本校教务系统' }} · {{ selectedJwSchool.status_label }} · 地址由后台检索</p>
            <div class="jw-grid">
              <el-form-item label="学号 / 用户名">
                <el-input v-model="jwAccountInput" placeholder="请输入学号" :disabled="!!boundAccount" />
              </el-form-item>
              <el-form-item label="密码">
                <el-input v-model="jwPassword" type="password" show-password placeholder="请输入密码" />
              </el-form-item>
            </div>
            <div v-if="jwCaptcha && !boundAccount" class="jw-captcha">
              <el-form-item label="验证码">
                <div class="jw-captcha-row">
                  <el-input v-model="jwCaptchaText" placeholder="请输入右侧验证码" />
                  <img v-if="jwCaptcha" :src="jwCaptcha.image_data_url" alt="验证码" class="jw-captcha-img" @click="refreshJwCaptcha" title="点击刷新" />
                  <el-button v-else @click="refreshJwCaptcha">获取验证码</el-button>
                </div>
              </el-form-item>
            </div>
            <div class="jw-actions">
              <template v-if="boundAccount">
                <el-tag type="success" effect="light">已绑定 {{ boundAccount.account_masked }} · {{ boundAccount.provider_name }}</el-tag>
                <el-button link type="danger" @click="unbindJwAccount">解除绑定</el-button>
              </template>
              <el-button v-else type="primary" :loading="binding" :disabled="!jwSchoolCode || (jwSchoolCode !== 'demo' && selectedJwSchool && !selectedJwSchool.sync_supported)" @click="bindJwAccount">绑定账号</el-button>
              <el-button type="primary" plain :loading="jwSyncing" :disabled="!boundAccount || (jwSchoolCode !== 'demo' && selectedJwSchool && !selectedJwSchool.sync_supported)" @click="syncFromJw">同步课表</el-button>
            </div>
            <el-alert v-if="jwError" :title="jwError" type="error" :closable="false" class="jw-error" />
            <p v-if="boundAccount?.last_error" class="jw-hint">上次同步：{{ boundAccount.last_error }}</p>
          </div>
        </el-tab-pane>
        <el-tab-pane label="文件导入" name="file">
          <el-alert
            title="各校均可导入 Excel、CSV、Word（.docx）及文字可复制的 PDF，无需先填写学校"
            description="课表需包含课程名称、星期、上课时间，以及教学周（周次）或起止日期。Word 请使用表格，PDF 请保留清晰的列。"
            type="info"
            :closable="false"
          />
          <div
            class="import-drop-zone"
            :class="{ 'is-dragging': importFileDragging }"
            @dragover.prevent="dragImportFileOver"
            @dragleave="dragImportFileLeave"
            @drop.prevent.stop="dropImportFile"
          >
            <strong>将课表文件拖到这里</strong>
            <input ref="importFileInput" type="file" accept=".xlsx,.xls,.csv,.docx,.pdf" class="hidden-file" @change="parseImportFile" />
            <div class="import-actions">
              <el-button :loading="parsing" :disabled="importing || jwSyncing" @click="importFileInput?.click()">选择课表文件</el-button>
              <el-button link @click="downloadTemplate">下载 CSV 模板</el-button>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
      <p v-if="importFileName" class="import-file-name">数据源：{{ importFileName }}</p>
      <template v-if="importPreview">
        <el-alert v-for="(warning, index) in importPreview.warnings" :key="index" :title="warning" type="warning" :closable="false" class="import-warning" />
        <form v-if="importPreview.required_periods?.length" class="grid-period-form" @submit.prevent="previewGridPdf">
          <p>已填入默认作息。请核对学期第一周，可按本校作息修改时间。导入后也可以在课表中编辑单门课程。</p>
          <div class="grid-period-times">
            <div v-for="period in importPreview.required_periods" :key="period">
              <strong>第 {{ period }} 节</strong>
              <input v-model="gridPeriodTimes[period]![0]" type="time" :aria-label="`第 ${period} 节开始时间`" required />
              <input v-model="gridPeriodTimes[period]![1]" type="time" :aria-label="`第 ${period} 节结束时间`" required />
            </div>
          </div>
          <el-button type="primary" native-type="submit" :loading="parsing">生成课程预览</el-button>
        </form>
        <template v-else>
        <div v-if="importPreview.issues.length" class="import-issues">
          <strong>{{ importPreview.issues.length }} 行未能识别</strong>
          <p v-for="issue in importPreview.issues" :key="issue.row">第 {{ issue.row }} 行：{{ issue.reason }}</p>
        </div>
        <div class="import-mode">
          <strong>导入方式</strong>
          <el-radio-group v-model="importMode">
            <el-radio value="append">追加（完全重复的课程自动跳过）</el-radio>
            <el-radio value="replace">覆盖同名同星期课程的时间与地点</el-radio>
          </el-radio-group>
        </div>
        <el-table :data="importPreview.rows" size="small" max-height="320" border>
          <el-table-column prop="source_row" label="源行" width="70" />
          <el-table-column prop="topic" label="课程名称" min-width="130" />
          <el-table-column label="星期" width="80"><template #default="{ row }">{{ weekdays[row.weekday - 1] }}</template></el-table-column>
          <el-table-column label="时间" width="140"><template #default="{ row }">{{ row.start_time }}–{{ row.end_time }}</template></el-table-column>
          <el-table-column label="教学周" min-width="190"><template #default="{ row }">{{ row.week_start }} 至 {{ row.week_end }}</template></el-table-column>
          <el-table-column prop="location" label="地点" min-width="110" />
          <el-table-column label="方式" width="80"><template #default="{ row }">{{ row.mode === 'online' ? '线上' : '线下' }}</template></el-table-column>
          <el-table-column label="操作" width="70"><template #default="{ $index }"><el-button link type="danger" @click="removeImportRow($index)">移除</el-button></template></el-table-column>
        </el-table>
        </template>
      </template>
      <el-empty v-else-if="!parsing && !jwSyncing" description="绑定账号同步或直接导入文件后，在这里预览课程" :image-size="60" />
      <template #footer>
        <el-button @click="importDialog = false">取消</el-button>
        <el-button type="primary" :loading="importing" :disabled="!importPreview?.rows.length" @click="commitImport">导入 {{ importPreview?.rows.length || 0 }} 节课</el-button>
      </template>
    </el-dialog>
    <el-dialog v-model="semesterDialog" title="切换学期" width="min(420px, 94vw)" append-to-body>
      <div class="semester-form">
        <el-form-item label="学年"><el-input-number v-model="semesterYear" :min=2020 :max=2035 controls-position="right" /></el-form-item>
        <el-form-item label="学期"><el-radio-group v-model="semesterTerm"><el-radio :value="1">第 1 学期</el-radio><el-radio :value="2">第 2 学期</el-radio></el-radio-group></el-form-item>
      </div>
      <template #footer><el-button @click="semesterDialog = false">取消</el-button><el-button type="primary" @click="applySemester">切换</el-button></template>
    </el-dialog>
    <el-dialog v-model="scanDialog" title="扫码导课" width="min(620px, 94vw)" append-to-body>
      <p class="dialog-subtitle">添加至{{ semesterLabel }}</p>
      <el-alert title="支持上传二维码图片自动识别（需浏览器支持），或把教务系统二维码解析后的课表文本粘贴到下方。" type="info" :closable="false" />
      <div class="scan-actions">
        <input ref="scanFileInput" type="file" accept="image/*" class="hidden-file" @change="decodeQrImage" />
        <el-button @click="scanFileInput?.click()">上传二维码图片</el-button>
      </div>
      <el-input v-model="scanText" type="textarea" :rows="8" placeholder="课程名称,星期,上课时间,教学周,地点&#10;高等数学,周一,08:00-09:30,1-16周,教三101" class="scan-text" />
      <template #footer>
        <el-button @click="scanDialog = false">取消</el-button>
        <el-button type="primary" :loading="parsing" @click="parseScanText">解析课程</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.week-panel { min-width: 0; }
.lesson-detail-title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.lesson-detail-title h3 { color: var(--text); font-size: 17px; overflow-wrap: anywhere; }
.lesson-detail dl { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 10px 14px; margin: 16px 0 0; }
.lesson-detail dt { color: var(--muted); }
.lesson-detail dd { margin: 0; overflow-wrap: anywhere; }
@media (max-width: 680px) {
  .week-panel { padding: 6px !important; }
  .week-panel .panel-title { padding: 5px 4px; }
  .week-panel .panel-title h2 { font-size: 14px; }
}
.grid-period-form { display: grid; justify-items: start; gap: 12px; margin: 12px 0; }
.grid-period-times { display: flex; flex-wrap: wrap; gap: 8px 20px; }
.grid-period-times > div { display: flex; align-items: center; gap: 6px; }
.grid-period-times strong { min-width: 60px; }
.grid-period-times input { padding: 4px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); color: var(--text); }
.course-time-input { width: 100%; min-height: 32px; padding: 0 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); color: var(--text); }
.portal-disclosure { margin: 12px 0; }
.portal-disclosure > summary { cursor: pointer; color: var(--accent-deep); font-weight: 600; }
.import-drop-zone {
  display: grid;
  justify-items: center;
  gap: 12px;
  margin: 14px 0;
  padding: 22px 14px;
  border: 1px dashed var(--line);
  border-radius: 12px;
  background: var(--panel);
  text-align: center;
}
.import-drop-zone.is-dragging {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent) 8%, var(--panel));
}
.import-drop-zone .import-actions { justify-content: center; }
.timetable-page{display:grid;gap:20px}
.imported-class{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px;border:1px solid var(--line);border-radius:12px;flex-wrap:wrap}.imported-class p{color:var(--muted);font-size:12px;margin-top:6px}.lesson-actions{display:flex;gap:10px}.form-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.form-pair :deep(.el-date-editor),.form-pair :deep(.el-select){width:100%}
.import-setup{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end;margin:14px 0}.import-setup.shared{margin:14px 0 4px}.import-setup :deep(.el-form-item){margin:0}.import-actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding-bottom:2px}.file-actions{margin:14px 0}.hidden-file{display:none}.import-file-name{font-size:12px;color:var(--muted);margin-bottom:10px}.import-warning{margin-bottom:6px}.import-issues{padding:10px 12px;border:1px solid var(--line);border-radius:10px;margin:10px 0;font-size:12px;color:var(--muted)}.import-issues p{margin-top:4px}.import-mode{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:12px 0;font-size:13px}
.jw-tabs{margin-top:4px}.jw-setup{display:grid;gap:10px;padding-top:14px}.jw-setup :deep(.el-form-item){margin:0}.jw-hint{font-size:12px;color:var(--muted);line-height:1.5}.jw-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.jw-captcha-row{display:flex;gap:10px;align-items:center}.jw-captcha-img{height:32px;cursor:pointer;border:1px solid var(--line);border-radius:6px}.jw-actions{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:4px}.jw-error{margin-top:4px}
.portal-card{border:1px solid color-mix(in srgb,var(--accent) 35%,var(--line));border-radius:14px;background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 8%,var(--panel)),var(--panel));padding:16px 18px;margin:12px 0 6px;display:grid;gap:12px}.portal-head{display:flex;gap:12px;align-items:center}.portal-icon{font-size:26px}.portal-title{display:grid;gap:2px}.portal-title strong{font-size:15px;color:var(--text)}.portal-title small{font-size:12px;color:var(--muted)}.portal-matched{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel)}.portal-info{display:grid;gap:3px;min-width:220px}.portal-info strong{font-size:14px}.portal-info span{font-size:12px;color:var(--accent);word-break:break-all}.portal-info small{font-size:11px;color:var(--muted);line-height:1.5}.portal-hint{font-size:12px;color:var(--muted);line-height:1.6}.portal-steps{display:flex;gap:8px;flex-wrap:wrap}.portal-steps span{font-size:11px;color:var(--muted);background:var(--surface-soft);border-radius:20px;padding:5px 10px}.portal-manual{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.timetable-hero{display:flex;flex-wrap:wrap;justify-content:space-between;gap:18px;padding:24px 28px;border:1px solid var(--line);border-radius:22px;background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 12%,var(--panel)),var(--panel));box-shadow:var(--shadow-sm)}
.semester-head{display:grid;gap:4px}.week-title{background:none;border:0;padding:0;font-size:28px;font-weight:800;color:var(--text);cursor:pointer;display:flex;gap:6px;align-items:center}.week-title span{font-size:16px;color:var(--muted)}.semester-label{font-size:14px;color:var(--muted)}.hero-hint{font-size:12px;color:var(--muted);line-height:1.6;max-width:520px;margin-top:6px}
.hero-actions{display:flex;gap:8px;align-items:center}.plus-button{width:44px;height:44px;border-radius:13px;border:0;background:var(--text);color:var(--panel);font-size:26px;line-height:1;cursor:pointer}
.secondary{margin-top:-6px;justify-content:flex-start}.dialog-subtitle{font-size:12px;color:var(--muted);margin-bottom:10px}.semester-form{display:grid;gap:8px}.scan-actions{margin:12px 0}.scan-text{width:100%}
.eyebrow{font-size:11px;font-weight:800;letter-spacing:.14em;color:var(--accent)}
h1,h2,p{margin:0}
h1{font-size:30px;margin:5px 0 8px}
.timetable-hero p{color:var(--muted);line-height:1.7;max-width:760px}
.week-nav{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.panel{padding:20px;border:1px solid var(--line);border-radius:18px;background:var(--panel);box-shadow:var(--shadow-sm);display:grid;gap:16px}
.panel-title{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
.panel-title h2{font-size:18px;margin-top:4px}
.legend{display:flex;align-items:center;gap:12px;font-size:12px;color:var(--muted)}
.today-list{display:grid;gap:10px}
.today-row{display:grid;grid-template-columns:150px 1fr auto;gap:12px;align-items:center;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--surface-soft)}
.today-row p{font-weight:600}
.today-row small{color:var(--muted)}
@media (max-width:640px){.today-row{grid-template-columns:1fr}}
</style>

<style>
.plus-popover .plus-menu{display:grid;gap:2px}
.plus-popover .plus-menu button{display:grid;gap:2px;text-align:left;width:100%;padding:10px 12px;border:0;border-radius:8px;background:transparent;cursor:pointer}
.plus-popover .plus-menu button:hover{background:var(--surface-soft)}
.plus-popover .plus-menu strong{font-size:13px;color:var(--text)}
.plus-popover .plus-menu small{font-size:11px;color:var(--muted)}
</style>
