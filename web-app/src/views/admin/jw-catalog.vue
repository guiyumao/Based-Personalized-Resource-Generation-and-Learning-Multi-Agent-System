<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { teacherApi, type ApiEnvelope } from '../../api'

type SchoolRow = {
  code: string
  name: string
  province: string
  level: string
  system_code: string
  system_name: string
  portal_url: string
  login_path: string
  status: 'active' | 'pending' | 'disabled'
  status_label: string
  sync_supported: boolean
  verify_note: string
  request_count: number
  verified_at: string | null
}

type SystemType = { code: string; name: string; provider: string | null; sync_supported: boolean }

const keyword = ref('')
const status = ref('')
const rows = ref<SchoolRow[]>([])
const systemTypes = ref<SystemType[]>([])
const loading = ref(false)
const editing = ref(false)
const current = ref<SchoolRow | null>(null)
const form = reactive({ base_url: '', login_path: '', system_code: '', status: 'active' as string, note: '' })
const verifyDialog = ref(false)
const verifyDomain = ref('')

async function load() {
  loading.value = true
  try {
    const { data } = await teacherApi.get<ApiEnvelope<SchoolRow[]>>('/teacher/jw-catalog/schools', {
      params: { keyword: keyword.value, status: status.value, limit: 50 },
    })
    rows.value = data.data
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '学校目录加载失败')
  } finally { loading.value = false }
}

function openEdit(row: SchoolRow) {
  current.value = row
  form.base_url = row.portal_url
  form.login_path = row.login_path
  form.system_code = row.system_code
  form.status = row.status
  form.note = row.verify_note
  editing.value = true
}

async function save() {
  if (!current.value) return
  try {
    const { data } = await teacherApi.put<ApiEnvelope<SchoolRow>>(
      `/teacher/jw-catalog/schools/${current.value.code}`,
      { ...form },
    )
    const index = rows.value.findIndex(item => item.code === data.data.code)
    if (index >= 0) rows.value[index] = data.data
    editing.value = false
    ElMessage.success(data.message || '已保存')
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '保存失败')
  }
}

function openVerify(row: SchoolRow) {
  current.value = row
  verifyDomain.value = row.portal_url.replace(/^https?:\/\//, '').split('/')[0]
  verifyDialog.value = true
}

async function verify() {
  if (!current.value) return
  try {
    const { data } = await teacherApi.post<ApiEnvelope<{ message: string }>>(
      `/teacher/jw-catalog/schools/${current.value.code}/verify`,
      null,
      { params: { domain: verifyDomain.value } },
    )
    verifyDialog.value = false
    ElMessage.success(data.data?.message || '探测完成')
    await load()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '探测失败')
  }
}

onMounted(async () => {
  await load()
  try {
    const { data } = await teacherApi.get<ApiEnvelope<SystemType[]>>('/teacher/jw-catalog/system-types')
    systemTypes.value = data.data
  } catch { /* optional reference data */ }
})
</script>

<template>
<div class="admin-module">
  <section class="workspace-panel">
    <div class="panel-heading">
      <div>
        <div class="panel-kicker">教务门户目录</div>
        <h2>学校 → 本校教务系统</h2>
        <p class="panel-note">门户地址由服务端检索，学生不填写网址。只有实测返回教务系统登录页的地址才可标为已收录；学校官网与教务处站点会被拒绝。</p>
      </div>
    </div>
    <div class="filter-row">
      <el-input v-model="keyword" placeholder="搜索学校名称" clearable style="width:260px" @keyup.enter="load" />
      <el-select v-model="status" placeholder="全部状态" clearable style="width:150px">
        <el-option label="已收录" value="active" />
        <el-option label="收录中" value="pending" />
        <el-option label="已停用" value="disabled" />
      </el-select>
      <el-button type="primary" :loading="loading" @click="load">查询</el-button>
    </div>
    <el-table :data="rows" v-loading="loading" size="small" stripe style="width:100%">
      <el-table-column prop="name" label="学校" min-width="160" />
      <el-table-column prop="province" label="省份" width="90" />
      <el-table-column label="教务系统" min-width="150">
        <template #default="{ row }">{{ row.system_name || '待收录' }}</template>
      </el-table-column>
      <el-table-column label="门户地址" min-width="220">
        <template #default="{ row }"><span class="url-cell">{{ row.portal_url || '—' }}</span></template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : row.status === 'disabled' ? 'danger' : 'warning'" effect="light">
            {{ row.status_label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="申请数" width="80" prop="request_count" />
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button link type="primary" @click="openVerify(row)">探测收录</el-button>
        </template>
      </el-table-column>
    </el-table>
    <div v-if="!rows.length && !loading" class="empty-state">没有匹配的学校，换个关键词试试。</div>
  </section>

  <section class="workspace-panel">
    <div class="panel-heading"><div><div class="panel-kicker">支持的系统类型</div><h2>服务端直连适配</h2></div></div>
    <div class="type-grid">
      <div v-for="item in systemTypes" :key="item.code" class="list-card static">
        <strong>{{ item.name }}</strong>
        <span>{{ item.code }} · {{ item.sync_supported ? '支持账号直连' : '仅支持跳转 / 文件导入' }}</span>
      </div>
    </div>
  </section>

  <el-dialog v-model="editing" title="维护该校教务系统" width="520px">
    <el-form label-position="top">
      <el-form-item label="教务系统地址（必须是教务系统登录入口，不能是学校官网）">
        <el-input v-model="form.base_url" placeholder="https://jwxt.xxx.edu.cn" />
      </el-form-item>
      <el-form-item label="登录路径"><el-input v-model="form.login_path" placeholder="/xtgl/login_slogin.html" /></el-form-item>
      <el-form-item label="系统类型">
        <el-select v-model="form.system_code" style="width:100%">
          <el-option v-for="item in systemTypes" :key="item.code" :label="item.name" :value="item.code" />
        </el-select>
      </el-form-item>
      <el-form-item label="状态">
        <el-select v-model="form.status" style="width:100%">
          <el-option label="已收录" value="active" />
          <el-option label="收录中" value="pending" />
          <el-option label="已停用" value="disabled" />
        </el-select>
      </el-form-item>
      <el-form-item label="核验备注"><el-input v-model="form.note" type="textarea" :rows="2" /></el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="editing = false">取消</el-button>
      <el-button type="primary" @click="save">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="verifyDialog" title="探测并收录本校教务系统" width="460px">
    <p class="panel-note">按常见教务主机名与登录路径逐级探测；找到登录页才会入库，官网/教务处站点不会算命中。</p>
    <el-form label-position="top">
      <el-form-item label="学校主域名"><el-input v-model="verifyDomain" placeholder="xx.edu.cn" /></el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="verifyDialog = false">取消</el-button>
      <el-button type="primary" @click="verify">开始探测</el-button>
    </template>
  </el-dialog>
</div>
</template>

<style src="./admin.css"></style>
<style scoped>
.panel-note{font-size:12px;color:var(--muted);line-height:1.6;margin:6px 0 0}
.filter-row{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}
.url-cell{font-size:12px;word-break:break-all}
.type-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;margin-top:12px}
</style>
