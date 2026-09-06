const app = angular.module('lawFirmMobileApp', []);

app.controller('MobileMainController', function ($scope, $http, $sce, $timeout) {
    $scope.serverStatus = "Checking...";
    $scope.newClient = {};
    $scope.clients = [];
    $scope.cases = [];
    $scope.newCase = {};
    $scope.newNotice = {};
    $scope.notices = [];

    // Authentication state
    $scope.isAuthenticated = false;
    $scope.currentUser = null;
    $scope.authError = "";
    $scope.authSuccess = "";
    $scope.loginData = {};
    $scope.registerData = { role: 'Advocate' };
    $scope.isLoginTab = true;

    // Mobile Navigation & View Tab State
    $scope.activeTab = 'home';
    $scope.caseFilter = 'all';

    $scope.setActiveTab = function (tab) {
        $scope.activeTab = tab;
        if (tab === 'calendar') {
            $scope.loadCalendarEvents();
        } else if (tab === 'home') {
            $scope.loadFocusWidgets();
        }
        window.scrollTo({ top: 0, behavior: 'smooth' });
    };

    $scope.setCaseFilter = function (filter) {
        $scope.caseFilter = filter;
    };

    $scope.filterCases = function (c) {
        if (!$scope.caseFilter || $scope.caseFilter === 'all') return true;
        if ($scope.caseFilter === 'active') return c.case_status === 'Active';
        if ($scope.caseFilter === 'hearing') return c.next_hearing_date && c.next_hearing_date !== 'N/A';
        if ($scope.caseFilter === 'pending_payment') return c.payment_status === 'Pending' || (c.fees_total - c.fees_paid > 0);
        return true;
    };

    // Mobile Bottom Sheet Modal States
    $scope.showAddCaseModal = false;
    $scope.showAddClientModal = false;
    $scope.showAddNoticeModal = false;
    $scope.showEditCaseModal = false;
    $scope.showCaseWorkspaceModal = false;
    $scope.showECourtsModal = false;
    $scope.showApprovalsModal = false;
    $scope.showProfileModal = false;
    $scope.showPrintBriefModal = false;
    $scope.showPrintInvoiceModal = false;

    // Critical Focus Hub State
    $scope.focusWidgets = {
        urgentHearings: [],
        highPriorityTasks: [],
        pendingApprovalsCount: 0
    };

    // Case Workspace Sub-tabs & Arrays
    $scope.activeCaseTab = 'focus'; // 'focus', 'notes', 'files', 'billing', 'strategy', 'chronology', 'witnesses'
    $scope.currentCase = null;
    $scope.currentCaseDetails = null;
    $scope.caseNotes = [];
    $scope.caseFiles = [];
    $scope.caseBilling = [];
    $scope.caseExpenses = [];
    $scope.caseTasks = [];
    $scope.caseStrategy = {};
    $scope.casePrecedents = [];
    $scope.caseChronology = [];
    $scope.caseWitnesses = [];

    // Form inputs
    $scope.newNoteItem = { is_internal: false };
    $scope.newBillingItem = {};
    $scope.newExpenseItem = {};
    $scope.newTaskItem = {};
    $scope.newChronologyItem = {};
    $scope.newWitnessItem = {};
    $scope.strategyForm = {};
    $scope.selectedCase = {};
    $scope.aiGenerating = false;

    // Smart Month Calendar State
    $scope.calendar = {
        currentMonth: new Date(),
        days: [],
        events: [],
        selectedEvents: [],
        selectedDate: null,
        monthName: ""
    };

    // Initialize calendar grid days immediately
    setTimeout(function() {
        if ($scope.generateCalendar) $scope.generateCalendar();
    }, 0);

    $scope.openAddCaseModal = function () { $scope.showAddCaseModal = true; };
    $scope.closeAddCaseModal = function () { $scope.showAddCaseModal = false; };

    $scope.openAddClientModal = function () { $scope.showAddClientModal = true; };
    $scope.closeAddClientModal = function () { $scope.showAddClientModal = false; };

    $scope.openAddNoticeModal = function () { $scope.showAddNoticeModal = true; };
    $scope.closeAddNoticeModal = function () { $scope.showAddNoticeModal = false; };

    $scope.openECourtsModal = function () { $scope.showECourtsModal = true; };
    $scope.closeECourtsModal = function () { $scope.showECourtsModal = false; };

    $scope.pendingUsers = [];
    $scope.fetchPendingUsers = function () {
        $http.get($scope.apiBaseUrl + '/api/admin/pending-approvals')
            .then(function (res) {
                $scope.pendingUsers = (res.data && res.data.pending_users) ? res.data.pending_users : (res.data || []);
            })
            .catch(function (err) {
                console.error("Error loading pending approvals:", err);
            });
    };

    $scope.openApprovalsModal = function () {
        $scope.fetchPendingUsers();
        $scope.showApprovalsModal = true;
    };
    $scope.closeApprovalsModal = function () { $scope.showApprovalsModal = false; };

    $scope.fetchCurrentProfile = function (callback) {
        if (!localStorage.getItem('lawFirmToken')) return;
        $http.get($scope.apiBaseUrl + '/api/auth/me')
            .then(function (res) {
                if (res.data && res.data.user) {
                    $scope.currentUser = res.data.user;
                    localStorage.setItem('currentUser', JSON.stringify(res.data.user));
                    if (callback) callback(res.data.user);
                }
            })
            .catch(function () {
                $http.get($scope.apiBaseUrl + '/api/users').then(function (res) {
                    const users = res.data || [];
                    if ($scope.currentUser && $scope.currentUser.user_id) {
                        const match = users.find(function (u) { return u.user_id === $scope.currentUser.user_id; });
                        if (match) {
                            $scope.currentUser = match;
                            localStorage.setItem('currentUser', JSON.stringify(match));
                            if (callback) callback(match);
                        }
                    }
                });
            });
    };

    $scope.openProfileModal = function () {
        $scope.profileData = {
            full_name: $scope.currentUser ? $scope.currentUser.full_name : '',
            email: $scope.currentUser ? $scope.currentUser.email : '',
            phone: $scope.currentUser ? $scope.currentUser.phone : '',
            role: $scope.currentUser ? $scope.currentUser.role : 'Advocate',
            password: ''
        };
        $scope.showProfileModal = true;

        $scope.fetchCurrentProfile(function (user) {
            $scope.profileData.full_name = user.full_name || '';
            $scope.profileData.email = user.email || '';
            $scope.profileData.phone = user.phone || '';
            $scope.profileData.role = user.role || 'Advocate';
        });
    };

    $scope.closeProfileModal = function () {
        $scope.showProfileModal = false;
    };

    $scope.updateProfile = function () {
        if (!$scope.profileData.full_name || !$scope.profileData.email) {
            alert("Full name and email address are required.");
            return;
        }

        $http.put($scope.apiBaseUrl + '/api/auth/profile', $scope.profileData)
            .then(function (res) {
                alert("Profile updated successfully!");
                if (res.data && res.data.user) {
                    $scope.currentUser = res.data.user;
                    localStorage.setItem('currentUser', JSON.stringify(res.data.user));
                }
                $scope.closeProfileModal();
            })
            .catch(function (err) {
                alert("Error updating profile: " + (err.data && err.data.error ? err.data.error : "Failed to update profile"));
            });
    };

    // Collapsible Critical Focus Hub State
    $scope.isFocusHubExpanded = true;
    $scope.toggleFocusHub = function () {
        $scope.isFocusHubExpanded = !$scope.isFocusHubExpanded;
    };

    // KPI Metrics & CRM Core arrays
    $scope.stats = { active_cases: 0, total_clients: 0, upcoming_hearings: 0, pending_tasks: 0 };
    $scope.team = [];
    $scope.pendingUsers = [];
    $scope.upcomingHearings = [];
    $scope.urgentTasks = [];

    // Critical Focus Hub State
    $scope.focusWidgets = {
        urgentHearings: [],
        upcomingHearings: [],
        urgentTasks: [],
        pendingApprovalsCount: 0
    };

    // e-Courts State
    $scope.eCourtsSearch = { query: '', category: '', court: '' };
    $scope.landmarkJudgments = [];
    $scope.eCourtsLoading = false;

    function formatApiUrl(url) {
        if (!url || !url.trim()) return 'http://localhost:5000';
        let u = url.trim().replace(/\/+$/, '');
        if (!u.startsWith('http://') && !u.startsWith('https://')) {
            u = 'http://' + u;
        }
        try {
            const parts = u.split('/');
            const hostPort = parts[2] || '';
            if (hostPort && !hostPort.includes(':')) {
                parts[2] = hostPort + ':5000';
                u = parts.join('/');
            }
        } catch (e) {}
        return u;
    }

    function getApiBaseUrl() {
        const storedUrl = localStorage.getItem('apiBaseUrl');
        if (storedUrl && storedUrl.trim()) {
            return formatApiUrl(storedUrl);
        }
        return 'http://192.168.1.37:5000';
    }

    $scope.apiBaseUrl = getApiBaseUrl();
    $scope.tempApiUrl = $scope.apiBaseUrl;

    function setAuthHeader(token) {
        if (token) {
            $http.defaults.headers.common['Authorization'] = 'Bearer ' + token;
        } else {
            delete $http.defaults.headers.common['Authorization'];
        }
    }

    $scope.updateApiBaseUrl = function (newUrl) {
        if (!newUrl || !newUrl.trim()) return;
        const formatted = formatApiUrl(newUrl);
        $scope.apiBaseUrl = formatted;
        localStorage.setItem('apiBaseUrl', formatted);
        $scope.checkServerStatus();
    };

    $scope.checkServerStatus = function () {
        $scope.serverStatus = "Connecting...";
        $http.get($scope.apiBaseUrl + '/api/status', { timeout: 4000 })
            .then(function (response) {
                if (response.data && response.data.message) {
                    $scope.serverStatus = "Server online.";
                } else {
                    $scope.serverStatus = "Server response error.";
                }
            })
            .catch(function () {
                $scope.serverStatus = "Server offline.";
            });
    };

    $scope.checkServerStatus();

    // Check localStorage session
    const savedToken = localStorage.getItem('lawFirmToken');
    const savedUser = localStorage.getItem('currentUser');
    if (savedToken && savedUser) {
        try {
            $scope.currentUser = JSON.parse(savedUser);
            setAuthHeader(savedToken);
            $scope.isAuthenticated = true;
            $scope.loadDashboardData();
        } catch (e) {
            localStorage.removeItem('currentUser');
            localStorage.removeItem('lawFirmToken');
        }
    }

    // Login
    $scope.login = function () {
        $scope.authError = "";
        $scope.authSuccess = "";
        $http.post($scope.apiBaseUrl + '/api/auth/login', $scope.loginData)
            .then(function (res) {
                if (res.data && res.data.user) {
                    $scope.currentUser = res.data.user;
                    $scope.isAuthenticated = true;
                    if (res.data.token) {
                        localStorage.setItem('lawFirmToken', res.data.token);
                        setAuthHeader(res.data.token);
                    }
                    localStorage.setItem('currentUser', JSON.stringify(res.data.user));
                    $scope.loadDashboardData();
                } else {
                    $scope.authError = res.data.error || res.data.message || "Invalid credentials";
                }
            })
            .catch(function (err) {
                $scope.authError = (err.data && (err.data.error || err.data.message)) ? (err.data.error || err.data.message) : "Network/Server Connection Failed";
            });
    };

    // Register Advocate
    $scope.register = function () {
        $scope.authError = "";
        $scope.authSuccess = "";
        $http.post($scope.apiBaseUrl + '/api/auth/register', $scope.registerData)
            .then(function (res) {
                if (res.data && res.data.message) {
                    $scope.authSuccess = res.data.message;
                    $scope.registerData = { role: 'Advocate' };
                    $scope.isLoginTab = true;
                } else {
                    $scope.authError = res.data.error || "Registration failed";
                }
            })
            .catch(function (err) {
                $scope.authError = (err.data && (err.data.error || err.data.message)) ? (err.data.error || err.data.message) : "Registration failed";
            });
    };

    // Logout
    $scope.logout = function () {
        $scope.isAuthenticated = false;
        $scope.currentUser = null;
        localStorage.removeItem('currentUser');
        localStorage.removeItem('lawFirmToken');
        setAuthHeader(null);
    };

    // Load All Data
    $scope.loadDashboardData = function () {
        $scope.fetchClients();
        $scope.fetchCases();
        $scope.fetchNotices();
        $scope.fetchTeam();
        $scope.fetchPendingUsers();
        $scope.loadFocusWidgets();
        $scope.loadCalendarEvents();
    };

    // CRITICAL FOCUS HUB
    $scope.loadFocusWidgets = function () {
        const events = $scope.calendar.events || [];
        const todayStr = formatLocalDate(new Date());

        // 1. Upcoming Hearings (today or future)
        $scope.focusWidgets.upcomingHearings = events
            .filter(function (e) {
                const evtDate = (e.date || e.event_date || '').toString().split('T')[0];
                return e.type === 'hearing' && evtDate && evtDate >= todayStr;
            })
            .sort(function (a, b) { return new Date(a.date) - new Date(b.date); })
            .slice(0, 5);

        // 2. Urgent Tasks (pending checklist tasks)
        $scope.focusWidgets.urgentTasks = events
            .filter(function (e) {
                return e.type === 'task' && e.status !== 'Completed';
            })
            .sort(function (a, b) { return new Date(a.date) - new Date(b.date); })
            .slice(0, 5);
    };

    $scope.updateMetrics = function () {
        $scope.stats.active_cases = $scope.cases.length || 0;
        $scope.stats.total_clients = $scope.clients.length || 0;
        $scope.stats.upcoming_hearings = $scope.cases.filter(function (c) { return c.next_hearing_date && c.next_hearing_date !== 'N/A'; }).length || 0;
        $scope.stats.pending_tasks = $scope.notices.length || 0;
    };

    $scope.fetchClients = function () {
        $http.get($scope.apiBaseUrl + '/api/clients').then(function (res) {
            $scope.clients = res.data || [];
            $scope.updateMetrics();
        });
    };

    $scope.fetchCases = function () {
        $http.get($scope.apiBaseUrl + '/api/cases').then(function (res) {
            $scope.cases = res.data || [];
            $scope.updateMetrics();
        });
    };

    $scope.fetchNotices = function () {
        $http.get($scope.apiBaseUrl + '/api/legal-notices').then(function (res) {
            $scope.notices = res.data || [];
            $scope.updateMetrics();
        });
    };

    $scope.fetchTeam = function () {
        $http.get($scope.apiBaseUrl + '/api/users').then(function (res) {
            $scope.team = res.data || [];
        });
    };

    $scope.fetchPendingUsers = function () {
        $http.get($scope.apiBaseUrl + '/api/admin/pending-approvals').then(function (res) {
            if (res.data && res.data.pending_users) {
                $scope.pendingUsers = res.data.pending_users;
                $scope.focusWidgets.pendingApprovalsCount = res.data.pending_users.length;
            } else {
                $scope.pendingUsers = [];
                $scope.focusWidgets.pendingApprovalsCount = 0;
            }
        });
    };
    function formatLocalDate(d) {
        if (!d) return '';
        const dateObj = new Date(d);
        if (isNaN(dateObj.getTime())) return String(d);
        const y = dateObj.getFullYear();
        const m = String(dateObj.getMonth() + 1).padStart(2, '0');
        const day = String(dateObj.getDate()).padStart(2, '0');
        return `${y}-${m}-${day}`;
    }

    // --- SMART MONTH GRID CALENDAR LOGIC ---
    $scope.loadCalendarEvents = function () {
        $http.get($scope.apiBaseUrl + '/api/calendar/events')
            .then(function (res) {
                $scope.calendar.events = res.data || [];
                $scope.generateCalendar();
                $scope.loadFocusWidgets();
            })
            .catch(function () {
                $scope.generateCalendar();
                $scope.loadFocusWidgets();
            });
    };

    // --- e-COURTS PRECEDENTS SEARCH ENGINE ---
    let searchDebounceTimer = null;
    let currentSearchRequestId = 0;

    $scope.openECourtsModal = function (initialQuery) {
        $scope.showECourtsModal = true;
        if (initialQuery) {
            $scope.eCourtsSearch.query = initialQuery;
        }
        $scope.searchECourtsJudgments(true);
    };

    $scope.closeECourtsModal = function () {
        $scope.showECourtsModal = false;
    };

    $scope.searchECourtsJudgments = function (immediate) {
        if (searchDebounceTimer) {
            $timeout.cancel(searchDebounceTimer);
        }

        const delay = immediate ? 0 : 350;

        searchDebounceTimer = $timeout(function () {
            const thisRequestId = ++currentSearchRequestId;
            $scope.eCourtsLoading = true;

            const q = $scope.eCourtsSearch ? ($scope.eCourtsSearch.query || '') : '';
            const cat = $scope.eCourtsSearch ? ($scope.eCourtsSearch.category || '') : '';
            const crt = $scope.eCourtsSearch ? ($scope.eCourtsSearch.court || '') : '';

            let url = $scope.apiBaseUrl + '/api/ecourts/landmark-judgments?q=' + encodeURIComponent(q) +
                '&category=' + encodeURIComponent(cat) +
                '&court=' + encodeURIComponent(crt);

            $http.get(url)
                .then(function (res) {
                    if (thisRequestId === currentSearchRequestId) {
                        $scope.eCourtsLoading = false;
                        $scope.landmarkJudgments = res.data.results || [];
                    }
                })
                .catch(function (err) {
                    if (thisRequestId === currentSearchRequestId) {
                        $scope.eCourtsLoading = false;
                        console.error("Error searching e-Courts judgments:", err);
                    }
                });
        }, delay);
    };

    $scope.searchECourts = function () {
        $scope.searchECourtsJudgments(true);
    };

    $scope.importLandmarkToActiveCase = function (landmark) {
        if (!$scope.currentCase || !$scope.currentCase.case_id) {
            alert("Please open an active matter from the docket first to import this precedent.");
            return;
        }

        $http.post($scope.apiBaseUrl + '/api/cases/' + $scope.currentCase.case_id + '/import-landmark-precedent', landmark)
            .then(function (res) {
                alert("Precedent \"" + landmark.title + "\" imported successfully into Case #" + $scope.currentCase.case_id + "!");
                $scope.loadCaseWorkspaceData($scope.currentCase.case_id);
            })
            .catch(function (err) {
                alert("Error importing precedent: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.generateCalendar = function () {
        const date = $scope.calendar.currentMonth || new Date();
        const year = date.getFullYear();
        const month = date.getMonth();

        $scope.calendar.monthName = date.toLocaleString('default', { month: 'long', year: 'numeric' });

        const firstDayIndex = new Date(year, month, 1).getDay();
        const lastDay = new Date(year, month + 1, 0).getDate();
        const prevLastDay = new Date(year, month, 0).getDate();

        const days = [];

        for (let i = firstDayIndex; i > 0; i--) {
            const dayDate = new Date(year, month - 1, prevLastDay - i + 1);
            days.push({ 
                date: dayDate, 
                dateStr: formatLocalDate(dayDate), 
                dayNum: prevLastDay - i + 1, 
                isCurrentMonth: false, 
                events: [],
                hasHearing: false,
                hasTask: false,
                hasCaseFiled: false
            });
        }

        for (let i = 1; i <= lastDay; i++) {
            const dayDate = new Date(year, month, i);
            days.push({ 
                date: dayDate, 
                dateStr: formatLocalDate(dayDate), 
                dayNum: i, 
                isCurrentMonth: true, 
                events: [],
                hasHearing: false,
                hasTask: false,
                hasCaseFiled: false
            });
        }

        const remainingCells = 42 - days.length;
        for (let i = 1; i <= remainingCells; i++) {
            const dayDate = new Date(year, month + 1, i);
            days.push({ 
                date: dayDate, 
                dateStr: formatLocalDate(dayDate), 
                dayNum: i, 
                isCurrentMonth: false, 
                events: [],
                hasHearing: false,
                hasTask: false,
                hasCaseFiled: false
            });
        }

        if ($scope.calendar.events && $scope.calendar.events.length > 0) {
            days.forEach(function (d) {
                d.events = $scope.calendar.events.filter(function (e) {
                    const evtDate = (e.date || e.event_date || e.hearing_date || e.due_date || '').toString().split('T')[0];
                    return evtDate === d.dateStr;
                });
                d.hasHearing = d.events.some(function(e) { return e.type === 'hearing'; });
                d.hasTask = d.events.some(function(e) { return e.type === 'task'; });
                d.hasCaseFiled = d.events.some(function(e) { return e.type === 'case_filed'; });
            });
        }

        $scope.calendar.days = days;

        const todayStr = formatLocalDate(new Date());
        let defaultDay = days.find(function(d) { return d.dateStr === todayStr; });
        if (!defaultDay) {
            defaultDay = days.find(function(d) { return d.events.length > 0; }) || days[0];
        }
        if (defaultDay && !$scope.calendar.selectedDate) {
            $scope.selectCalendarDate(defaultDay);
        } else if ($scope.calendar.selectedDate) {
            const reselect = days.find(function(d) { return d.dateStr === $scope.calendar.selectedDate; });
            if (reselect) $scope.selectCalendarDate(reselect);
        }
    };

    $scope.prevMonth = function () {
        $scope.calendar.currentMonth.setMonth($scope.calendar.currentMonth.getMonth() - 1);
        $scope.calendar.currentMonth = new Date($scope.calendar.currentMonth);
        $scope.generateCalendar();
    };

    $scope.nextMonth = function () {
        $scope.calendar.currentMonth.setMonth($scope.calendar.currentMonth.getMonth() + 1);
        $scope.calendar.currentMonth = new Date($scope.calendar.currentMonth);
        $scope.generateCalendar();
    };

    $scope.selectCalendarDate = function (day) {
        $scope.calendar.selectedDate = day.dateStr;
        $scope.calendar.selectedDateObj = day.date;
        $scope.calendar.selectedEvents = day.events || [];
    };

    // ==============================================================
    // 100% FEATURE WORKSPACE: CASE DETAILS, FILES, STRATEGY, BILLING
    // ==============================================================
    $scope.openCaseWorkspace = function (c) {
        $scope.currentCase = c;
        $scope.showCaseWorkspaceModal = true;
        $scope.activeCaseTab = 'focus';
        $scope.loadCaseWorkspaceData(c.case_id);
    };

    $scope.closeCaseWorkspace = function () {
        $scope.showCaseWorkspaceModal = false;
        $scope.currentCase = null;
    };

    $scope.setCaseTab = function (tab) {
        $scope.activeCaseTab = tab;
    };

    $scope.loadCaseWorkspaceData = function (caseId) {
        // Details
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/details').then(function (res) {
            $scope.currentCaseDetails = res.data;
        });

        // Notes & Summary
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/notes').then(function (res) {
            $scope.caseNotes = res.data || [];
        });

        // Documents & Files
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/files').then(function (res) {
            $scope.caseFiles = res.data || [];
        });

        // Billing
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/billing').then(function (res) {
            $scope.caseBilling = res.data.items || res.data || [];
        });

        // Expenses
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/expenses').then(function (res) {
            $scope.caseExpenses = res.data.items || res.data || [];
        });

        // Tasks
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/tasks').then(function (res) {
            $scope.caseTasks = res.data || [];
        });

        // Strategy & Solver
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/strategy').then(function (res) {
            $scope.caseStrategy = res.data || {};
            $scope.strategyForm = angular.copy($scope.caseStrategy);
        });

        // Precedents
        $http.get($scope.apiBaseUrl + '/api/cases/' + caseId + '/precedents').then(function (res) {
            $scope.casePrecedents = res.data || [];
        });
    };

    // 1. SUMMARY & NOTES LOG
    $scope.addCaseNote = function () {
        if (!$scope.currentCase || !$scope.newNoteItem.note_text) return;
        $http.post($scope.apiBaseUrl + '/api/cases/' + $scope.currentCase.case_id + '/notes', $scope.newNoteItem)
            .then(function () {
                $scope.newNoteItem = { is_internal: false };
                $scope.loadCaseWorkspaceData($scope.currentCase.case_id);
            });
    };

    // 2. DOCUMENT FOLDER UPLOAD & VIEWING
    $scope.getCaseFileUrl = function (fileItem) {
        if (!fileItem) return '#';
        if (fileItem.file_path) {
            return $scope.apiBaseUrl + '/uploads/' + fileItem.file_path;
        }
        let rawToken = localStorage.getItem('lawFirmToken') || localStorage.getItem('authToken') || localStorage.getItem('token') || '';
        if (rawToken) {
            rawToken = rawToken.replace(/^"(.*)"$/, '$1');
        }
        if (fileItem.file_id) {
            return $scope.apiBaseUrl + '/api/files/' + fileItem.file_id + '?token=' + encodeURIComponent(rawToken);
        }
        return '#';
    };

    $scope.openCaseFile = function (fileItem) {
        const url = $scope.getCaseFileUrl(fileItem);
        if (url && url !== '#') {
            window.open(url, '_blank');
        }
    };

    $scope.uploadCaseFile = function () {
        if (!$scope.currentCase || !$scope.currentCase.case_id) return;
        const fileInput = document.getElementById('mobileCaseFileInput');
        if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
            alert("Please select a document or media file to attach.");
            return;
        }

        const formData = new FormData();
        formData.append('file', fileInput.files[0]);
        formData.append('category', 'Evidence & Filings');

        $http.post($scope.apiBaseUrl + '/api/cases/' + $scope.currentCase.case_id + '/files', formData, {
            headers: { 'Content-Type': undefined },
            transformRequest: angular.identity
        }).then(function () {
            alert("File uploaded and attached to case matter successfully!");
            fileInput.value = '';
            $scope.loadCaseWorkspaceData($scope.currentCase.case_id);
        }).catch(function (err) {
            alert("Error uploading file: " + (err.data && err.data.error ? err.data.error : "Upload failed"));
        });
    };

    // 3. BILLING & INVOICE
    $scope.addBillingEntry = function () {
        if (!$scope.currentCase) return;
        $http.post($scope.apiBaseUrl + '/api/cases/' + $scope.currentCase.case_id + '/billing', $scope.newBillingItem)
            .then(function () {
                $scope.newBillingItem = {};
                $scope.loadCaseWorkspaceData($scope.currentCase.case_id);
            });
    };

    $scope.addExpenseEntry = function () {
        if (!$scope.currentCase) return;
        $http.post($scope.apiBaseUrl + '/api/cases/' + $scope.currentCase.case_id + '/expenses', $scope.newExpenseItem)
            .then(function () {
                $scope.newExpenseItem = {};
                $scope.loadCaseWorkspaceData($scope.currentCase.case_id);
            });
    };

    // 4. CASE STRATEGY & AI SOLVER GENERATOR
    $scope.generateAiStrategy = function () {
        if (!$scope.currentCase) return;
        $scope.aiGenerating = true;
        $http.post($scope.apiBaseUrl + '/api/cases/' + $scope.currentCase.case_id + '/generate-ai-strategy', $scope.strategyForm)
            .then(function (res) {
                $scope.aiGenerating = false;
                $scope.loadCaseWorkspaceData($scope.currentCase.case_id);
            })
            .catch(function () {
                $scope.aiGenerating = false;
            });
    };

    // 5. CASE TASKS
    $scope.addCaseTask = function () {
        if (!$scope.currentCase) return;
        $http.post($scope.apiBaseUrl + '/api/cases/' + $scope.currentCase.case_id + '/tasks', $scope.newTaskItem)
            .then(function () {
                $scope.newTaskItem = {};
                $scope.loadCaseWorkspaceData($scope.currentCase.case_id);
            });
    };

    // 6. PRINT BRIEF & INVOICE PDF GENERATOR
    $scope.printCaseBrief = function (c) {
        $scope.briefCase = c || $scope.currentCase;
        $scope.showPrintBriefModal = true;
    };

    $scope.printInvoice = function (n) {
        $scope.invoiceNotice = n;
        $scope.showPrintInvoiceModal = true;
    };

    $scope.triggerPdfPrint = function () {
        window.print();
    };

    // Add Client & Case Core
    $scope.addClient = function () {
        $http.post($scope.apiBaseUrl + '/api/clients', $scope.newClient)
            .then(function () {
                $scope.newClient = {};
                $scope.closeAddClientModal();
                $scope.fetchClients();
            });
    };

    $scope.addCase = function () {
        $http.post($scope.apiBaseUrl + '/api/cases', $scope.newCase)
            .then(function () {
                $scope.newCase = {};
                $scope.closeAddCaseModal();
                $scope.fetchCases();
            });
    };

    // Edit Case
    $scope.openEditCaseModal = function (c) {
        $scope.selectedCase = angular.copy(c);
        $scope.showEditCaseModal = true;
    };

    $scope.closeEditCaseModal = function () {
        $scope.showEditCaseModal = false;
        $scope.selectedCase = null;
    };

    $scope.updateCase = function () {
        if (!$scope.selectedCase || !$scope.selectedCase.case_id) return;
        $http.put($scope.apiBaseUrl + '/api/cases/' + $scope.selectedCase.case_id, $scope.selectedCase)
            .then(function () {
                $scope.closeEditCaseModal();
                $scope.fetchCases();
                $scope.fetchStats();
            });
    };

    // Add Legal Notice
    $scope.addLegalNotice = function () {
        $scope.noticeSubmitting = true;
        const formData = new FormData();
        formData.append('client_name', $scope.newNotice.client_name || '');
        formData.append('respondent_name', $scope.newNotice.respondent_name || '');
        formData.append('notice_date', $scope.newNotice.notice_date || '');
        formData.append('tracking_number', $scope.newNotice.tracking_number || '');

        const fileInput = document.getElementById('mobileNoticeFileInput');
        if (fileInput && fileInput.files.length > 0) {
            formData.append('document', fileInput.files[0]);
        }

        $http.post($scope.apiBaseUrl + '/api/legal-notices', formData, {
            headers: { 'Content-Type': undefined },
            transformRequest: angular.identity
        }).then(function () {
            $scope.noticeSubmitting = false;
            $scope.newNotice = {};
            $scope.closeAddNoticeModal();
            $scope.fetchNotices();
        }).catch(function () {
            $scope.noticeSubmitting = false;
        });
    };

    // Trigger Reminders
    $scope.triggerReminders = function () {
        $http.post($scope.apiBaseUrl + '/api/dashboard/trigger-reminders', {})
            .then(function (res) {
                alert("Reminders scan completed! Dispatched " + (res.data.hearings_count || 0) + " hearing reminders.");
            });
    };

    // e-Courts Search
    $scope.searchECourts = function () {
        if (!$scope.eCourtsSearch.query) return;
        $scope.eCourtsLoading = true;
        $http.get($scope.apiBaseUrl + '/api/ecourts/landmark-judgments?q=' + encodeURIComponent($scope.eCourtsSearch.query))
            .then(function (res) {
                $scope.eCourtsLoading = false;
                $scope.landmarkJudgments = res.data.results || res.data || [];
            })
            .catch(function () {
                $scope.eCourtsLoading = false;
            });
    };

    // External Court Links
    $scope.openBombayHighCourt = function () {
        window.open('https://bombayhighcourt.gov.in/bhc/', '_blank');
    };

    $scope.trackCNR = function (cnr) {
        window.open('https://services.ecourts.gov.in/ecourtindia_v6/', '_blank');
    };

    // Approvals
    $scope.processUserApproval = function (userId, action) {
        $http.post($scope.apiBaseUrl + '/api/admin/approve-user', { user_id: userId, action: action })
            .then(function () {
                $scope.fetchPendingUsers();
                $scope.fetchTeam();
            });
    };

    // Theme Toggle with LocalStorage Persistence
    const savedTheme = localStorage.getItem('theme');
    $scope.isLightTheme = (savedTheme === 'light');
    if ($scope.isLightTheme) {
        document.body.classList.add('light-theme');
    }

    $scope.toggleTheme = function () {
        $scope.isLightTheme = !$scope.isLightTheme;
        if ($scope.isLightTheme) {
            document.body.classList.add('light-theme');
            localStorage.setItem('theme', 'light');
        } else {
            document.body.classList.remove('light-theme');
            localStorage.setItem('theme', 'dark');
        }
    };

    // Ensure initial calendar days grid is generated synchronously!
    $scope.generateCalendar();
});
