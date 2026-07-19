<template>
  <div class="user-management-view">
    <section class="admin-heading">
      <div>
        <p>系统管理</p>
        <h2>用户管理</h2>
      </div>
      <el-button type="primary" :icon="Plus" @click="openCreate">新增用户</el-button>
    </section>

    <section class="admin-panel">
      <div class="filter-bar">
        <el-input v-model="filters.keyword" clearable :prefix-icon="Search" placeholder="用户名、姓名或科室" />
        <el-select v-model="filters.role">
          <el-option label="全部角色" value="all" />
          <el-option label="管理员" value="admin" />
          <el-option label="医生" value="doctor" />
        </el-select>
        <el-select v-model="filters.enabled">
          <el-option label="全部状态" value="all" />
          <el-option label="已启用" value="enabled" />
          <el-option label="已停用" value="disabled" />
        </el-select>
        <el-button :icon="RefreshLeft" @click="resetFilters">重置</el-button>
      </div>

      <template v-if="users.length">
        <div class="table-meta">
          <span>共 {{ filteredUsers.length }} 位用户</span>
          <span v-if="!filteredUsers.length">没有匹配当前筛选条件的用户</span>
        </div>

        <el-table v-if="filteredUsers.length" :data="pageUsers" size="small">
          <el-table-column label="用户名" min-width="128">
            <template #default="{ row }">
              <strong>{{ row.username }}</strong>
            </template>
          </el-table-column>
          <el-table-column prop="displayName" label="显示名称" min-width="120" />
          <el-table-column label="角色" width="100">
            <template #default="{ row }">
              <el-tag size="small" :type="row.role === 'admin' ? 'danger' : 'primary'">{{ roleLabel(row.role) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="department" label="所属科室" min-width="128" />
          <el-table-column label="状态" width="96">
            <template #default="{ row }">
              <el-tag size="small" :type="row.enabled ? 'success' : 'info'">{{ row.enabled ? '启用' : '停用' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="236" fixed="right" align="center">
            <template #default="{ row }">
              <div class="user-row-actions" aria-label="用户管理操作">
                <el-button text type="primary" @click="openEdit(row)">编辑</el-button>
                <el-button text @click="resetPassword(row)">重置密码</el-button>
                <el-button text :type="row.enabled ? 'danger' : 'success'" @click="confirmToggle(row)">
                  {{ row.enabled ? '停用' : '启用' }}
                </el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>

        <el-empty v-else :image-size="72" description="没有匹配当前筛选条件的用户" />

        <div v-if="filteredUsers.length" class="pagination-row">
          <span>第 {{ currentPage }} / {{ totalPages }} 页</span>
          <el-pagination v-model:current-page="currentPage" :page-size="pageSize" :total="filteredUsers.length" layout="prev, pager, next" background />
        </div>
      </template>

      <el-empty v-else :image-size="88" description="暂无用户">
        <el-button type="primary" @click="openCreate">创建首个用户</el-button>
      </el-empty>
    </section>

    <UserFormDialog v-model="formVisible" :user="editingUser" :users="users" :session="session" :save-user="saveUser" @saved="handleSaved" />
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, RefreshLeft, Search } from '@element-plus/icons-vue'
import UserFormDialog from '../components/UserFormDialog.vue'
import { filterUsers } from '../domain/admin'

const props = defineProps({
  users: { type: Array, default: () => [] },
  session: { type: Object, default: () => ({}) },
  saveUser: { type: Function, required: true },
  toggleUser: { type: Function, required: true },
  addLog: { type: Function, required: true }
})

const pageSize = 10
const currentPage = ref(1)
const formVisible = ref(false)
const editingUser = ref(null)
const filters = reactive({ keyword: '', role: 'all', enabled: 'all' })
const filteredUsers = computed(() => filterUsers(props.users, filters))
const totalPages = computed(() => Math.max(1, Math.ceil(filteredUsers.value.length / pageSize)))
const pageUsers = computed(() => filteredUsers.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize))

watch(() => [filters.keyword, filters.role, filters.enabled], () => { currentPage.value = 1 })
watch([totalPages, () => props.users.length], () => {
  if (currentPage.value > totalPages.value) currentPage.value = totalPages.value
}, { immediate: true })

function resetFilters() {
  filters.keyword = ''
  filters.role = 'all'
  filters.enabled = 'all'
}

function roleLabel(role) {
  return role === 'admin' ? '管理员' : '医生'
}

function openCreate() {
  editingUser.value = null
  formVisible.value = true
}

function openEdit(user) {
  editingUser.value = user
  formVisible.value = true
}

function handleSaved(user) {
  editingUser.value = user
}

function currentAdmin(user) {
  const matchesSessionId = Boolean(props.session.userId && user.id === props.session.userId)
  const matchesSessionUsername = !props.session.userId && String(user.username).trim().toLocaleLowerCase() === String(props.session.username).trim().toLocaleLowerCase()
  return props.session.role === 'admin' && (matchesSessionId || matchesSessionUsername)
}

async function confirmToggle(user) {
  const enabled = !user.enabled
  if (!enabled && currentAdmin(user)) {
    ElMessage.warning('不能停用当前已登录的管理员账号，请使用其他管理员账号执行此操作')
    return
  }

  try {
    await ElMessageBox.confirm(`确定${enabled ? '启用' : '停用'}用户 ${user.displayName || user.username} 吗？`, '确认用户状态', {
      type: 'warning',
      confirmButtonText: enabled ? '启用用户' : '停用用户',
      cancelButtonText: '取消'
    })
    const saved = props.toggleUser(user.id, enabled)
    if (!saved) throw new Error('未找到需要更新的用户')
    ElMessage.success(`用户已${enabled ? '启用' : '停用'}`)
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message || '更新用户状态失败')
  }
}

async function resetPassword(user) {
  try {
    await ElMessageBox.confirm(`确定将 ${user.displayName || user.username} 的密码重置为 123456 吗？`, '确认重置密码', {
      type: 'warning',
      confirmButtonText: '重置密码',
      cancelButtonText: '取消'
    })
    const saved = props.saveUser({ ...user, password: '123456' })
    if (!saved) throw new Error('未找到需要重置密码的用户')
    props.addLog({ module: 'users', action: 'reset-password', detail: user.username })
    ElMessage.success('密码已重置为 123456')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message || '密码重置失败')
  }
}
</script>

<style scoped>
.user-management-view {
  width: 100%;
  max-width: none;
  margin: 0;
  display: grid;
  gap: 18px;
}

.admin-heading,
.filter-bar,
.pagination-row,
.table-meta {
  display: flex;
  align-items: center;
  gap: 10px;
}

.admin-heading {
  justify-content: space-between;
}

.admin-heading p {
  margin: 0;
  color: #2d8cf0;
  font-size: 13px;
  font-weight: 800;
}

.admin-heading h2 {
  margin: 4px 0 0;
  color: #17233d;
  font-size: 26px;
  font-weight: 800;
}

.admin-panel {
  min-width: 0;
  border: 1px solid #e0eaf2;
  border-radius: 8px;
  background: #fff;
  box-shadow: 0 2px 8px rgba(23, 35, 61, .04);
}

.filter-bar {
  flex-wrap: wrap;
  padding: 14px;
  border-bottom: 1px solid #e6edf3;
}

.filter-bar :deep(.el-input) {
  width: 238px;
}

.filter-bar :deep(.el-select) {
  width: 132px;
}

.table-meta {
  justify-content: space-between;
  padding: 12px 14px 0;
  color: #718096;
  font-size: 12px;
}

.user-row-actions {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  white-space: nowrap;
}

.user-row-actions :deep(.el-button) {
  margin-left: 0;
  padding: 0 4px;
}

.pagination-row {
  justify-content: space-between;
  padding: 14px;
  color: #718096;
  font-size: 12px;
}

.admin-panel :deep(.el-empty) {
  padding: 42px 0;
}

.admin-panel strong {
  color: #24364b;
}

:global(.dark) .admin-heading h2,
:global(.dark) .admin-panel strong {
  color: #f4f8fc;
}

:global(.dark) .admin-panel {
  border-color: #2a4056;
  background: #142131;
}

:global(.dark) .filter-bar {
  border-color: #27394f;
}

@media (max-width: 720px) {
  .admin-heading {
    align-items: flex-start;
    flex-direction: column;
  }

  .filter-bar {
    align-items: stretch;
  }

  .filter-bar :deep(.el-input),
  .filter-bar :deep(.el-select) {
    width: 100%;
  }

  .pagination-row {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
