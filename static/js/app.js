/* 基于大数据的太阳能热水器健康度评估与故障诊断平台 — 前端主逻辑 */

new Vue({
    el: '#app',

    data: {
        loggedIn: false,
        user: {},
        currentPage: 'dashboard',
        sidebarCollapsed: false,
        currentTime: '',

        // 登录
        loginForm: { username: '', password: '' },
        loginError: '',
        loginLoading: false,

        // Toast 全局提示
        toast: { show: false, msg: '', type: 'success' },

        // 仪表盘
        statCards: [],
        recentFaults: [],
        trendDays: '7',
        trendDevice: '',

        // 设备管理
        allDevices: [],
        devices: { list: [], total: 0 },
        deviceSearch: { keyword: '', status: '', page: 1, page_size: 10 },
        deviceDetail: { show: false, data: {}, fields: [] },
        deviceModal: {
            show: false,
            isEdit: false,
            form: {
                device_code: '', device_name: '', address: '',
                install_date: '', model: '', collector_area: 0,
                rated_power: 0, tank_capacity: 0, status: '在线'
            }
        },

        // 数据上传
        uploadFile: null,
        uploadLoading: false,
        uploadPreview: null,
        uploadSubmitting: false,
        dataRecords: { list: [], total: 0 },
        dataQuery: { device_id: '', start_date: '', end_date: '', page: 1, page_size: 20 },

        // 健康评估
        assessForm: { device_id: '', days: '30' },
        assessResult: null,
        assessLoading: false,
        assessHistory: { list: [], total: 0 },
        assessQuery: { device_id: '', page: 1, page_size: 20 },
        weightForm: {
            temp_reach_rate: 30,
            energy_efficiency: 25,
            stability: 20,
            runtime_reasonability: 15,
            data_integrity: 10
        },
        dimLabels: {
            temp_reach_rate: '温度达标率',
            energy_efficiency: '能效比',
            stability: '设备稳定性',
            runtime_reasonability: '运行时长合理性',
            data_integrity: '数据完整性'
        },

        // 故障诊断
        diagForm: { device_id: '', days: '30' },
        diagResult: null,
        diagLoading: false,
        faultRecords: { list: [], total: 0 },
        faultQuery: { device_id: '', status: '', page: 1, page_size: 20 },
        faultModal: { show: false, data: {}, form: { status: '待处理', remark: '' } },

        // 报告导出
        reportForm: {
            device_id: '',
            start_date: '',
            end_date: ''
        },

        // 规则配置
        faultRules: [],
        ruleModal: { show: false, form: {} },

        // 用户管理
        userList: [],
        userModal: {
            show: false,
            isEdit: false,
            form: { username: '', real_name: '', password: '', role: 'operator', status: 1 }
        },
    },

    computed: {
        pageTitle() {
            const titles = {
                dashboard: '系统概览',
                devices: '设备管理',
                upload: '数据上传',
                assessment: '健康评估',
                diagnosis: '故障诊断',
                report: '报告导出',
                rules: '规则配置',
                users: '用户管理'
            };
            return titles[this.currentPage] || '';
        },
        weightTotal() {
            return Object.values(this.weightForm).reduce((s, v) => s + Number(v), 0);
        }
    },

    created() {
        this.chartInstances = {};
        this._initTime();
        this._checkLogin();
    },

    methods: {
        /* ===== 全局工具 ===== */

        _initTime() {
            const update = () => {
                const now = new Date();
                const pad = n => String(n).padStart(2, '0');
                this.currentTime = `${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())} `
                    + `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
            };
            update();
            setInterval(update, 1000);
        },

        showToast(msg, type = 'success') {
            this.toast = { show: true, msg, type };
            setTimeout(() => { this.toast.show = false; }, 3000);
        },

        async _fetch(url, options = {}) {
            try {
                const res = await fetch(url, {
                    headers: { 'Content-Type': 'application/json' },
                    ...options
                });
                return await res.json();
            } catch (e) {
                return { code: 500, msg: '网络请求失败' };
            }
        },

        /* ===== 认证 ===== */

        async _checkLogin() {
            const res = await this._fetch('/api/current_user');
            if (res.code === 200) {
                this.loggedIn = true;
                this.user = res.data;
                this._afterLogin();
            }
        },

        async doLogin() {
            if (!this.loginForm.username || !this.loginForm.password) {
                this.loginError = '请输入用户名和密码';
                return;
            }
            this.loginLoading = true;
            this.loginError = '';
            const res = await this._fetch('/api/login', {
                method: 'POST',
                body: JSON.stringify(this.loginForm)
            });
            this.loginLoading = false;
            if (res.code === 200) {
                this.user = res.data;
                this.loggedIn = true;
                this._afterLogin();
            } else {
                this.loginError = res.msg || '登录失败';
            }
        },

        async doLogout() {
            await this._fetch('/api/logout', { method: 'POST' });
            this.loggedIn = false;
            this.user = {};
            this.currentPage = 'dashboard';
            this.loginForm = { username: '', password: '' };
        },

        _afterLogin() {
            this.loadAllDevices();
            this.goto('dashboard');
            if (this.user.role === 'admin') {
                this.loadWeights();
            }
        },

        /* ===== 导航 ===== */

        goto(page) {
            this.currentPage = page;
            this.$nextTick(() => {
                if (page === 'dashboard') this._initDashboard();
                else if (page === 'devices') this.loadDevices();
                else if (page === 'upload') { this.loadDataRecords(); }
                else if (page === 'assessment') this.loadAssessHistory();
                else if (page === 'diagnosis') this.loadFaultRecords();
                else if (page === 'rules') this.loadRules();
                else if (page === 'users') this.loadUsers();
                else if (page === 'report') {
                    // 默认本月起止日期
                    const now = new Date();
                    const pad = n => String(n).padStart(2, '0');
                    this.reportForm.start_date = `${now.getFullYear()}-${pad(now.getMonth()+1)}-01`;
                    this.reportForm.end_date = `${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())}`;
                }
            });
        },

        /* ===== 仪表盘 ===== */

        async _initDashboard() {
            await Promise.all([
                this.loadDashboardStats(),
                this.loadTempTrend(),
                this.loadFaultDistribution(),
                this.loadStatusSummary(),
                this.loadRecentFaults()
            ]);
        },

        async loadDashboardStats() {
            const res = await this._fetch('/api/dashboard/stats');
            if (res.code !== 200) return;
            const d = res.data;
            this.statCards = [
                {
                    label: '设备总数',
                    value: d.total_devices,
                    color: 'linear-gradient(135deg,#1a2f5e,#2a4080)',
                    icon: '<rect x="2" y="5" width="16" height="12" rx="1.5"/><path d="M7 5V3.5C7 3 7.5 2 8.5 2h3C12.5 2 13 3 13 3.5V5"/>'
                },
                {
                    label: '在线设备',
                    value: d.online_devices,
                    color: 'linear-gradient(135deg,#2e7d32,#43a047)',
                    icon: '<circle cx="10" cy="10" r="6"/><path d="M7 10l2 2 4-4" stroke="white" stroke-width="1.6" fill="none"/>'
                },
                {
                    label: '平均健康分',
                    value: d.avg_score || '—',
                    color: 'linear-gradient(135deg,#f57c00,#ff9800)',
                    icon: '<circle cx="10" cy="10" r="7"/><path d="M10 6v4l3 2" stroke="white" stroke-width="1.6" fill="none"/>'
                },
                {
                    label: '本月故障数',
                    value: d.month_faults,
                    color: 'linear-gradient(135deg,#c62828,#e53935)',
                    icon: '<path d="M10 2l2 5h5l-4 3 1.5 5L10 12l-4.5 3L7 10 3 7h5z"/>'
                },
                {
                    label: '待处理故障',
                    value: d.pending_faults,
                    color: 'linear-gradient(135deg,#e65100,#f57c00)',
                    icon: '<circle cx="10" cy="10" r="7"/><path d="M10 6v4M10 14h.01" stroke="white" stroke-width="2" fill="none"/>'
                }
            ];
        },

        async loadTempTrend() {
            const params = new URLSearchParams({ days: this.trendDays });
            if (this.trendDevice) params.set('device_id', this.trendDevice);
            const res = await this._fetch('/api/dashboard/temp_trend?' + params);
            if (res.code !== 200) return;
            this._renderTempChart(res.data);
        },

        _renderTempChart(data) {
            const el = document.getElementById('chart-temp');
            if (!el) return;
            if (this.chartInstances.temp) this.chartInstances.temp.dispose();
            const chart = echarts.init(el);
            this.chartInstances.temp = chart;

            const days = data.map(r => r.day);
            const temps = data.map(r => r.avg_temp ? Number(r.avg_temp.toFixed(1)) : null);
            const envs = data.map(r => r.avg_env ? Number(r.avg_env.toFixed(1)) : null);
            const solar = data.map(r => r.avg_solar ? Number(r.avg_solar.toFixed(0)) : null);

            chart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
                legend: { data: ['水温', '环境温度', '日照强度'], bottom: 0, textStyle: { fontSize: 12 } },
                grid: { left: 50, right: 60, top: 20, bottom: 36 },
                xAxis: { type: 'category', data: days, axisLabel: { fontSize: 11, rotate: days.length > 14 ? 30 : 0 } },
                yAxis: [
                    { type: 'value', name: '温度(℃)', nameTextStyle: { fontSize: 11 }, axisLabel: { fontSize: 11 }, splitLine: { lineStyle: { type: 'dashed' } } },
                    { type: 'value', name: '日照(W/m²)', nameTextStyle: { fontSize: 11 }, axisLabel: { fontSize: 11 }, splitLine: { show: false } }
                ],
                series: [
                    { name: '水温', type: 'line', data: temps, smooth: true, lineStyle: { color: '#f57c00', width: 2 }, itemStyle: { color: '#f57c00' }, connectNulls: true },
                    { name: '环境温度', type: 'line', data: envs, smooth: true, lineStyle: { color: '#1a2f5e', width: 2, type: 'dashed' }, itemStyle: { color: '#1a2f5e' }, connectNulls: true },
                    { name: '日照强度', type: 'bar', yAxisIndex: 1, data: solar, itemStyle: { color: 'rgba(255,193,7,0.35)' }, barMaxWidth: 20 }
                ]
            });
        },

        async loadFaultDistribution() {
            const res = await this._fetch('/api/dashboard/fault_distribution');
            if (res.code !== 200) return;
            const el = document.getElementById('chart-fault');
            if (!el) return;
            if (this.chartInstances.fault) this.chartInstances.fault.dispose();
            const chart = echarts.init(el);
            this.chartInstances.fault = chart;

            const data = res.data;
            chart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
                grid: { left: 60, right: 16, top: 16, bottom: 24 },
                xAxis: { type: 'category', data: data.map(r => r.fault_type), axisLabel: { fontSize: 10, rotate: 15 } },
                yAxis: { type: 'value', minInterval: 1, axisLabel: { fontSize: 11 } },
                series: [{
                    type: 'bar',
                    data: data.map(r => r.cnt),
                    barMaxWidth: 36,
                    itemStyle: {
                        color: (params) => {
                            const colors = ['#f57c00','#1a2f5e','#2e7d32','#c62828','#1565c0','#6a1b9a','#00838f'];
                            return colors[params.dataIndex % colors.length];
                        }
                    },
                    label: { show: true, position: 'top', fontSize: 11 }
                }]
            });
        },

        async loadStatusSummary() {
            const res = await this._fetch('/api/device/status_summary');
            if (res.code !== 200) return;
            const el = document.getElementById('chart-status');
            if (!el) return;
            if (this.chartInstances.status) this.chartInstances.status.dispose();
            const chart = echarts.init(el);
            this.chartInstances.status = chart;

            const colorMap = { '在线': '#43a047', '离线': '#9e9e9e', '维修中': '#f57c00' };
            chart.setOption({
                tooltip: { trigger: 'item', formatter: '{b}: {c} 台 ({d}%)' },
                legend: { bottom: 0, textStyle: { fontSize: 12 } },
                series: [{
                    type: 'pie',
                    radius: ['40%', '68%'],
                    center: ['50%', '44%'],
                    data: res.data.map(r => ({
                        name: r.status,
                        value: r.cnt,
                        itemStyle: { color: colorMap[r.status] || '#90a4ae' }
                    })),
                    label: { fontSize: 12 },
                    emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.5)' } }
                }]
            });
        },

        async loadRecentFaults() {
            const res = await this._fetch('/api/dashboard/recent_faults');
            if (res.code === 200) this.recentFaults = res.data;
        },

        /* ===== 设备管理 ===== */

        async loadAllDevices() {
            const res = await this._fetch('/api/devices/all');
            if (res.code === 200) this.allDevices = res.data;
        },

        async loadDevices() {
            const p = this.deviceSearch;
            const params = new URLSearchParams({
                page: p.page, page_size: p.page_size,
                keyword: p.keyword, status: p.status
            });
            const res = await this._fetch('/api/devices?' + params);
            if (res.code === 200) this.devices = res.data;
        },

        changePage(scope, dir) {
            if (scope === 'device') {
                this.deviceSearch.page += dir;
                this.loadDevices();
            } else if (scope === 'data') {
                this.dataQuery.page += dir;
                this.loadDataRecords();
            } else if (scope === 'assess') {
                this.assessQuery.page += dir;
                this.loadAssessHistory();
            } else if (scope === 'fault') {
                this.faultQuery.page += dir;
                this.loadFaultRecords();
            }
        },

        openDeviceModal(device) {
            if (device) {
                this.deviceModal.isEdit = true;
                this.deviceModal.form = { ...device };
            } else {
                this.deviceModal.isEdit = false;
                this.deviceModal.form = {
                    device_code: '', device_name: '', address: '',
                    install_date: '', model: '', collector_area: 0,
                    rated_power: 0, tank_capacity: 0, status: '在线'
                };
            }
            this.deviceModal.show = true;
        },

        async saveDevice() {
            const form = this.deviceModal.form;
            if (!form.device_name || !form.address || !form.install_date || !form.model) {
                this.showToast('请填写必填项', 'error');
                return;
            }
            let res;
            if (this.deviceModal.isEdit) {
                res = await this._fetch(`/api/devices/${form.id}`, { method: 'PUT', body: JSON.stringify(form) });
            } else {
                if (!form.device_code) { this.showToast('请填写设备编号', 'error'); return; }
                res = await this._fetch('/api/devices', { method: 'POST', body: JSON.stringify(form) });
            }
            if (res.code === 200) {
                this.showToast(res.msg);
                this.deviceModal.show = false;
                this.loadDevices();
                this.loadAllDevices();
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async deleteDevice(device) {
            if (!confirm(`确定删除设备 ${device.device_code} 吗？此操作同时删除关联数据。`)) return;
            const res = await this._fetch(`/api/devices/${device.id}`, { method: 'DELETE' });
            if (res.code === 200) {
                this.showToast('删除成功');
                this.loadDevices();
                this.loadAllDevices();
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async viewDeviceDetail(device) {
            const res = await this._fetch(`/api/devices/${device.id}`);
            if (res.code !== 200) return;
            const d = res.data;
            this.deviceDetail.data = d;
            this.deviceDetail.fields = [
                { label: '设备编号', value: d.device_code },
                { label: '设备名称', value: d.device_name },
                { label: '安装地址', value: d.address },
                { label: '安装日期', value: d.install_date },
                { label: '型号规格', value: d.model },
                { label: '集热面积', value: d.collector_area + ' m²' },
                { label: '额定功率', value: d.rated_power + ' W' },
                { label: '水箱容量', value: d.tank_capacity + ' L' },
                { label: '当前状态', value: d.status }
            ];
            this.deviceDetail.show = true;
            this.$nextTick(() => {
                this._renderDeviceDetailCharts(d.id);
            });
        },

        async _renderDeviceDetailCharts(deviceId) {
            const [dataRes, scoreRes] = await Promise.all([
                this._fetch(`/api/device/${deviceId}/data_chart?days=30`),
                this._fetch(`/api/device/${deviceId}/score_trend`)
            ]);

            const el1 = document.getElementById('chart-detail-temp');
            if (el1 && dataRes.code === 200) {
                if (this.chartInstances.detailTemp) this.chartInstances.detailTemp.dispose();
                const c = echarts.init(el1);
                this.chartInstances.detailTemp = c;
                const rows = dataRes.data;
                c.setOption({
                    tooltip: { trigger: 'axis' },
                    grid: { left: 44, right: 12, top: 12, bottom: 24 },
                    xAxis: { type: 'category', data: rows.map(r => r.day), axisLabel: { fontSize: 10, rotate: 20 } },
                    yAxis: { type: 'value', axisLabel: { fontSize: 10 } },
                    series: [
                        { name: '平均水温', type: 'line', data: rows.map(r => r.avg_temp ? +r.avg_temp.toFixed(1) : null), smooth: true, lineStyle: { color: '#f57c00', width: 2 }, itemStyle: { color: '#f57c00' }, connectNulls: true },
                        { name: '最高', type: 'line', data: rows.map(r => r.max_temp ? +r.max_temp.toFixed(1) : null), smooth: true, lineStyle: { color: '#e53935', width: 1, type: 'dashed' }, itemStyle: { color: '#e53935' }, connectNulls: true },
                        { name: '最低', type: 'line', data: rows.map(r => r.min_temp ? +r.min_temp.toFixed(1) : null), smooth: true, lineStyle: { color: '#1a2f5e', width: 1, type: 'dashed' }, itemStyle: { color: '#1a2f5e' }, connectNulls: true }
                    ],
                    legend: { data: ['平均水温', '最高', '最低'], bottom: 0, textStyle: { fontSize: 10 } }
                });
            }

            const el2 = document.getElementById('chart-detail-score');
            if (el2 && scoreRes.code === 200) {
                if (this.chartInstances.detailScore) this.chartInstances.detailScore.dispose();
                const c2 = echarts.init(el2);
                this.chartInstances.detailScore = c2;
                const rows2 = scoreRes.data.slice().reverse();
                c2.setOption({
                    tooltip: { trigger: 'axis' },
                    grid: { left: 44, right: 12, top: 12, bottom: 24 },
                    xAxis: { type: 'category', data: rows2.map(r => r.assess_date ? r.assess_date.slice(0,10) : ''), axisLabel: { fontSize: 10 } },
                    yAxis: { type: 'value', min: 0, max: 100, axisLabel: { fontSize: 10 } },
                    series: [{
                        name: '健康分', type: 'line', data: rows2.map(r => r.score),
                        smooth: true, lineStyle: { color: '#43a047', width: 2 },
                        itemStyle: { color: '#43a047' },
                        areaStyle: { color: 'rgba(67,160,71,0.12)' },
                        markLine: { data: [{ type: 'average', name: '均值' }], lineStyle: { color: '#f57c00', type: 'dashed' } }
                    }]
                });
            }
        },

        deviceStatusClass(status) {
            if (status === '在线') return 'device-online';
            if (status === '离线') return 'device-offline';
            return 'device-repair';
        },

        /* ===== 数据上传 ===== */

        handleFileDrop(e) {
            const file = e.dataTransfer.files[0];
            if (file) this._setUploadFile(file);
        },

        handleFileSelect(e) {
            const file = e.target.files[0];
            if (file) this._setUploadFile(file);
        },

        _setUploadFile(file) {
            const ext = file.name.split('.').pop().toLowerCase();
            if (!['csv', 'json'].includes(ext)) {
                this.showToast('仅支持 CSV 和 JSON 文件', 'error');
                return;
            }
            this.uploadFile = file;
            this.uploadPreview = null;
        },

        clearUpload() {
            this.uploadFile = null;
            this.uploadPreview = null;
            this.$refs.fileInput.value = '';
        },

        async previewFile() {
            if (!this.uploadFile) return;
            this.uploadLoading = true;
            const fd = new FormData();
            fd.append('file', this.uploadFile);
            try {
                const res = await fetch('/api/upload/preview', { method: 'POST', body: fd });
                const data = await res.json();
                if (data.code === 200) {
                    this.uploadPreview = data.data;
                } else {
                    this.showToast(data.msg, 'error');
                }
            } catch {
                this.showToast('解析失败', 'error');
            }
            this.uploadLoading = false;
        },

        async submitUpload() {
            if (!this.uploadFile) return;
            this.uploadSubmitting = true;
            const fd = new FormData();
            fd.append('file', this.uploadFile);
            try {
                const res = await fetch('/api/upload/submit', { method: 'POST', body: fd });
                const data = await res.json();
                if (data.code === 200) {
                    this.showToast(data.msg);
                    this.clearUpload();
                    this.loadDataRecords();
                } else {
                    this.showToast(data.msg, 'error');
                }
            } catch {
                this.showToast('导入失败', 'error');
            }
            this.uploadSubmitting = false;
        },

        async loadDataRecords() {
            const q = this.dataQuery;
            const params = new URLSearchParams({ page: q.page, page_size: q.page_size });
            if (q.device_id) params.set('device_id', q.device_id);
            if (q.start_date) params.set('start_date', q.start_date);
            if (q.end_date) params.set('end_date', q.end_date);
            const res = await this._fetch('/api/upload/records?' + params);
            if (res.code === 200) this.dataRecords = res.data;
        },

        /* ===== 健康评估 ===== */

        async runAssessment() {
            if (!this.assessForm.device_id) {
                this.showToast('请选择设备', 'error');
                return;
            }
            this.assessLoading = true;
            this.assessResult = null;
            const res = await this._fetch('/api/assessment/run', {
                method: 'POST',
                body: JSON.stringify({ device_id: this.assessForm.device_id, days: Number(this.assessForm.days) })
            });
            this.assessLoading = false;
            if (res.code === 200) {
                this.assessResult = res.data;
                this.loadAssessHistory();
                this.showToast('评估完成');
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async batchAssessment() {
            if (!confirm('将对所有设备执行健康评估，可能需要几秒钟，确定继续？')) return;
            this.assessLoading = true;
            const res = await this._fetch('/api/assessment/batch', { method: 'POST' });
            this.assessLoading = false;
            if (res.code === 200) {
                this.showToast(`批量评估完成，共 ${res.data.length} 台设备`);
                this.loadAssessHistory();
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async loadAssessHistory() {
            const q = this.assessQuery;
            const params = new URLSearchParams({ page: q.page, page_size: q.page_size });
            if (q.device_id) params.set('device_id', q.device_id);
            const res = await this._fetch('/api/assessment/history?' + params);
            if (res.code === 200) this.assessHistory = res.data;
        },

        async loadWeights() {
            const res = await this._fetch('/api/assessment/weights');
            if (res.code === 200) {
                Object.assign(this.weightForm, res.data);
            }
        },

        async saveWeights() {
            if (this.weightTotal !== 100) {
                this.showToast('权重合计必须为100%', 'error');
                return;
            }
            const res = await this._fetch('/api/assessment/weights', {
                method: 'PUT',
                body: JSON.stringify(this.weightForm)
            });
            if (res.code === 200) {
                this.showToast('权重已更新');
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        scoreLevelClass(score) {
            if (score === null || score === undefined) return 'score-nodata';
            if (score >= 85) return 'score-excellent';
            if (score >= 70) return 'score-good';
            if (score >= 55) return 'score-fair';
            if (score >= 40) return 'score-poor';
            return 'score-danger';
        },

        scoreClass(score) {
            if (score >= 85) return 'score-text-excellent';
            if (score >= 70) return 'score-text-good';
            if (score >= 55) return 'score-text-fair';
            if (score >= 40) return 'score-text-poor';
            return 'score-text-danger';
        },

        levelTagClass(level) {
            const map = {
                '优秀': 'tag tag-ok',
                '良好': 'tag tag-admin',
                '一般': 'tag tag-warn',
                '较差': 'tag tag-fault',
                '危险': 'tag tag-err'
            };
            return map[level] || 'tag';
        },

        /* ===== 故障诊断 ===== */

        async runDiagnosis() {
            if (!this.diagForm.device_id) {
                this.showToast('请选择设备', 'error');
                return;
            }
            this.diagLoading = true;
            this.diagResult = null;
            const res = await this._fetch('/api/diagnosis/run', {
                method: 'POST',
                body: JSON.stringify({ device_id: this.diagForm.device_id, days: Number(this.diagForm.days) })
            });
            this.diagLoading = false;
            if (res.code === 200) {
                this.diagResult = res.data;
                this.loadFaultRecords();
                if (res.data.new_faults > 0) {
                    this.showToast(`新增 ${res.data.new_faults} 条故障记录`);
                } else {
                    this.showToast(res.data.total_triggered === 0 ? '未检测到异常' : '故障已存档');
                }
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async batchDiagnosis() {
            if (!confirm('将对所有设备执行故障诊断，确定继续？')) return;
            this.diagLoading = true;
            const res = await this._fetch('/api/diagnosis/batch', { method: 'POST' });
            this.diagLoading = false;
            if (res.code === 200) {
                this.showToast(res.msg);
                this.loadFaultRecords();
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async loadFaultRecords() {
            const q = this.faultQuery;
            const params = new URLSearchParams({ page: q.page, page_size: q.page_size });
            if (q.device_id) params.set('device_id', q.device_id);
            if (q.status) params.set('status', q.status);
            const res = await this._fetch('/api/diagnosis/records?' + params);
            if (res.code === 200) this.faultRecords = res.data;
        },

        openFaultUpdate(fault) {
            this.faultModal.data = fault;
            this.faultModal.form = { status: fault.status, remark: fault.remark || '' };
            this.faultModal.show = true;
        },

        async saveFaultUpdate() {
            const res = await this._fetch(`/api/diagnosis/records/${this.faultModal.data.id}`, {
                method: 'PUT',
                body: JSON.stringify(this.faultModal.form)
            });
            if (res.code === 200) {
                this.showToast('更新成功');
                this.faultModal.show = false;
                this.loadFaultRecords();
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        statusClass(status) {
            if (status === '待处理') return 'status-pending';
            if (status === '处理中') return 'status-processing';
            if (status === '已处理') return 'status-done';
            return '';
        },

        /* ===== 报告导出 ===== */

        exportReport(type) {
            if (!this.reportForm.device_id) {
                this.showToast('请选择设备', 'error');
                return;
            }
            const params = new URLSearchParams({
                device_id: this.reportForm.device_id,
                start_date: this.reportForm.start_date,
                end_date: this.reportForm.end_date
            });
            const url = `/api/report/export/${type}?` + params;
            // 通过新标签页触发下载
            const a = document.createElement('a');
            a.href = url;
            a.target = '_blank';
            a.click();
        },

        /* ===== 规则配置 ===== */

        async loadRules() {
            const res = await this._fetch('/api/diagnosis/rules');
            if (res.code === 200) this.faultRules = res.data;
        },

        openRuleEdit(rule) {
            this.ruleModal.form = { ...rule };
            this.ruleModal.show = true;
        },

        async saveRule() {
            const res = await this._fetch(`/api/diagnosis/rules/${this.ruleModal.form.id}`, {
                method: 'PUT',
                body: JSON.stringify(this.ruleModal.form)
            });
            if (res.code === 200) {
                this.showToast('规则已更新');
                this.ruleModal.show = false;
                this.loadRules();
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async toggleRule(rule) {
            const newEnabled = rule.enabled ? 0 : 1;
            const res = await this._fetch(`/api/diagnosis/rules/${rule.id}`, {
                method: 'PUT',
                body: JSON.stringify({ ...rule, enabled: newEnabled })
            });
            if (res.code === 200) {
                rule.enabled = newEnabled;
                this.showToast(newEnabled ? '规则已启用' : '规则已停用');
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        /* ===== 用户管理 ===== */

        async loadUsers() {
            const res = await this._fetch('/api/users');
            if (res.code === 200) this.userList = res.data;
        },

        openUserModal(user) {
            if (user) {
                this.userModal.isEdit = true;
                this.userModal.form = { ...user, password: '' };
            } else {
                this.userModal.isEdit = false;
                this.userModal.form = { username: '', real_name: '', password: '', role: 'operator', status: 1 };
            }
            this.userModal.show = true;
        },

        async saveUser() {
            const form = this.userModal.form;
            if (!form.real_name) { this.showToast('姓名不能为空', 'error'); return; }
            if (!this.userModal.isEdit && (!form.username || !form.password)) {
                this.showToast('用户名和密码不能为空', 'error'); return;
            }
            let res;
            if (this.userModal.isEdit) {
                res = await this._fetch(`/api/users/${form.id}`, { method: 'PUT', body: JSON.stringify(form) });
            } else {
                res = await this._fetch('/api/users', { method: 'POST', body: JSON.stringify(form) });
            }
            if (res.code === 200) {
                this.showToast(res.msg);
                this.userModal.show = false;
                this.loadUsers();
            } else {
                this.showToast(res.msg, 'error');
            }
        },

        async deleteUser(user) {
            if (!confirm(`确定删除用户 ${user.real_name} 吗？`)) return;
            const res = await this._fetch(`/api/users/${user.id}`, { method: 'DELETE' });
            if (res.code === 200) {
                this.showToast('删除成功');
                this.loadUsers();
            } else {
                this.showToast(res.msg, 'error');
            }
        }
    }
});
