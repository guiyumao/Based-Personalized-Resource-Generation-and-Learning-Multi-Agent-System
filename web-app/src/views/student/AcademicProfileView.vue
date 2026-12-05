<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import {
  teacherApi,
  type ApiEnvelope,
  type AcademicProfile,
  type JwSchoolItem,
  type JwSchoolPortalResult,
} from '../../api'

const router = useRouter()
const loading = ref(false)
const saving = ref(false)
const profile = ref<AcademicProfile>({ user_id: 0, school: '', department: '', enrollment_year: null, edit_count: 0, remaining_edits: 3 })
const departments = ['软件学院', '计算机学院', '信息学院', '其他院系']
const years = Array.from({ length: 12 }, (_, index) => new Date().getFullYear() - index)

// 学校来自后台全国目录；教务系统地址由后台按校检索，不接受手动填写网址。
const schoolOptions = ref<JwSchoolItem[]>([])
const schoolSearching = ref(false)
const schoolPortal = ref<JwSchoolPortalResult | null>(null)
const portalLoading = ref(false)
const requesting = ref(false)
const currentSchool = computed(() => profile.value.school?.trim() || '')

async function searchSchools(keyword: string) {
  schoolSearching.value = true
  try {
    const { data } = await teacherApi.get<ApiEnvelope<JwSchoolItem[]>>('/learning/jw/schools', {
      params: { keyword, limit: 30 },
    })
    schoolOptions.value = data.data
  } catch {
    schoolOptions.value = []
  } finally {
    schoolSearching.value = false
  }
}

async function resolvePortal(school?: string, schoolCode?: string) {
  portalLoading.value = true
  try {
    const params: Record<string, string> = {}
    if (schoolCode) params.school_code = schoolCode
    else if (school) params.school = school
    const { data } = await teacherApi.get<ApiEnvelope<JwSchoolPortalResult>>('/learning/jw/school-portal', { params })
    schoolPortal.value = data.data
  } catch { /* keep the profile form usable without the portal context */ }
  finally { portalLoading.value = false }
}

function openPortal(url: string) {
  const win = window.open(url, '_blank', 'noopener,noreferrer')
  if (!win) ElMessage.warning('浏览器拦截了弹窗，请允许后重试或手动复制地址打开')
}

async function requestOnboarding() {
  if (!currentSchool.value) { ElMessage.warning('请先选择学校'); return }
  requesting.value = true
  try {
    const { data } = await teacherApi.post<ApiEnvelope<{ code: string; name: string }>>('/learning/jw/schools/request', {
      school: currentSchool.value,
    })
    ElMessage.success(data.message || '已提交收录申请')
    await resolvePortal(currentSchool.value)
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '提交失败')
  } finally { requesting.value = false }
}

watch(currentSchool, (school) => {
  if (school) resolvePortal(school)
  else schoolPortal.value = null
})

async function load() {
  loading.value = true
  try {
    const { data } = await teacherApi.get<ApiEnvelope<AcademicProfile>>('/learning/profile/academic')
    profile.value = data.data
    if (currentSchool.value) await resolvePortal(currentSchool.value)
  } catch {
    ElMessage.error('基础信息加载失败')
  } finally { loading.value = false }
}

async function save() {
  saving.value = true
  try {
    const { data } = await teacherApi.put<ApiEnvelope<AcademicProfile>>('/learning/profile/academic', {
      school: profile.value.school,
      department: profile.value.department,
      enrollment_year: profile.value.enrollment_year,
    })
    profile.value = data.data
    resolvePortal(currentSchool.value || undefined)
    ElMessage.success(data.message || '已保存')
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '保存失败')
  } finally { saving.value = false }
}

onMounted(load)
</script>

<template>
  <div class="academic-page" v-loading="loading">
    <header class="academic-hero">
      <el-button text @click="router.back()">← 返回</el-button>
      <h1>基础信息</h1>
    </header>
    <el-alert
      :title="`学校信息只能更改 3 次，还剩 ${profile.remaining_edits} 次机会，请谨慎修改`"
      :type="profile.remaining_edits <= 1 ? 'warning' : 'info'"
      :closable="false"
      show-icon
    />
    <div class="info-card">
      <div class="info-row">
        <span>学校</span>
        <el-select
          v-model="profile.school"
          placeholder="输入学校名称搜索（全国院校目录）"
          filterable
          remote
          allow-create
          reserve-keyword
          clearable
          :remote-method="searchSchools"
          :loading="schoolSearching"
        >
          <el-option
            v-for="item in schoolOptions"
            :key="item.code"
            :label="item.province ? `${item.name}（${item.province}·${item.level}）` : item.name"
            :value="item.name"
          />
        </el-select>
      </div>
      <div class="info-row">
        <span>院系</span>
        <el-select v-model="profile.department" placeholder="请选择院系" filterable allow-create>
          <el-option v-for="item in departments" :key="item" :label="item" :value="item" />
        </el-select>
      </div>
      <div class="info-row">
        <span>入学年份</span>
        <el-select v-model="profile.enrollment_year" placeholder="请选择入学年份">
          <el-option v-for="year in years" :key="year" :label="String(year)" :value="year" />
        </el-select>
      </div>
    </div>
    <div class="portal-card" v-loading="portalLoading">
      <div class="portal-head">
        <span class="portal-icon">🎓</span>
        <div class="portal-title">
          <strong>本校教务系统</strong>
          <small>地址由后台按所选学校自动检索，无需手动填写</small>
        </div>
      </div>
      <template v-if="schoolPortal?.portal">
        <div class="portal-matched">
          <div class="portal-info">
            <strong>{{ schoolPortal.portal.system_name }}</strong>
            <span>{{ schoolPortal.portal.url }}</span>
            <small v-if="schoolPortal.portal.note">{{ schoolPortal.portal.note }}</small>
          </div>
          <el-button type="primary" @click="openPortal(schoolPortal!.portal!.url)">前往教务系统 ↗</el-button>
        </div>
        <p class="portal-hint">{{ schoolPortal.hint }}</p>
        <p class="portal-note">在新标签页登录后查看课表，回到「我的课程表 → 教务系统导课」即可导入。</p>
      </template>
      <template v-else>
        <p class="portal-hint">{{ schoolPortal?.hint || '选择学校后自动检索该校教务系统入口。' }}</p>
        <div class="portal-manual">
          <el-button v-if="schoolPortal?.can_request && currentSchool" :loading="requesting" @click="requestOnboarding">
            申请收录本校教务系统
          </el-button>
          <span class="portal-note">未收录的学校可先使用「文件导入」上传课表。</span>
        </div>
      </template>
    </div>
    <el-button type="primary" class="confirm" :loading="saving" :disabled="profile.remaining_edits <= 0" @click="save">确认</el-button>
  </div>
</template>

<style scoped>
.academic-page{max-width:720px;margin:0 auto;display:grid;gap:18px}
.academic-hero{display:flex;align-items:center;gap:12px}.academic-hero h1{font-size:22px;margin:0}
.info-card{border:1px solid var(--line);border-radius:16px;background:var(--panel);overflow:hidden}
.info-row{display:grid;grid-template-columns:96px 1fr;gap:12px;align-items:center;padding:14px 18px;border-bottom:1px solid var(--line)}
.info-row:last-child{border-bottom:0}.info-row>span{font-size:13px;color:var(--muted)}
.confirm{justify-self:end;min-width:120px}
.portal-card{border:1px solid color-mix(in srgb,var(--accent) 35%,var(--line));border-radius:16px;background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 8%,var(--panel)),var(--panel));padding:18px 20px;display:grid;gap:14px}
.portal-head{display:flex;gap:12px;align-items:center}.portal-icon{font-size:28px}.portal-title{display:grid;gap:3px}.portal-title strong{font-size:15px}.portal-title small{font-size:12px;color:var(--muted)}
.portal-matched{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:14px;border:1px solid var(--line);border-radius:12px;background:var(--panel)}
.portal-info{display:grid;gap:4px;min-width:220px}.portal-info strong{font-size:14px}.portal-info span{font-size:12px;color:var(--accent);word-break:break-all}.portal-info small{font-size:11px;color:var(--muted);line-height:1.5}
.portal-hint{font-size:12px;color:var(--muted);line-height:1.6}.portal-note{font-size:11px;color:var(--muted);line-height:1.6}
.portal-manual{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
</style>
