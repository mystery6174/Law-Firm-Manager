const app = angular.module('lawFirmApp', []);

app.config(['$httpProvider', function ($httpProvider) {
    // Allows seamless API calls through ngrok free tier tunnels without interstitial HTML warnings
    $httpProvider.defaults.headers.common['ngrok-skip-browser-warning'] = 'true';
}]);

app.controller('MainController', function ($scope, $http, $sce, $timeout) {
    $scope.serverStatus = "Checking...";
    $scope.newClient = {};
    $scope.clients = [];
    $scope.cases = [];
    $scope.newCase = {};

    // Authentication state
    $scope.isAuthenticated = false;
    $scope.currentUser = null;
    $scope.authError = "";
    $scope.authSuccess = "";
    $scope.loginData = {};
    $scope.registerData = { role: 'Advocate' };
    $scope.isLoginTab = true; // Toggle between Login and Register views

    // View Tab & Side Menu State
    $scope.activeView = 'dashboard';
    $scope.showSideMenu = false;
    $scope.caseFilter = 'all';

    $scope.setActiveView = function (view) {
        $scope.activeView = view;
        $scope.showSideMenu = false;
        window.scrollTo({ top: 0, behavior: 'smooth' });
    };

    $scope.toggleSideMenu = function () {
        $scope.showSideMenu = !$scope.showSideMenu;
    };

    $scope.showAddCaseModal = false;
    $scope.showAddClientModal = false;
    $scope.showAddNoticeModal = false;

    $scope.openAddCaseModal = function () { $scope.showAddCaseModal = true; };
    $scope.closeAddCaseModal = function () { $scope.showAddCaseModal = false; };

    $scope.openAddClientModal = function () { $scope.showAddClientModal = true; };
    $scope.closeAddClientModal = function () { $scope.showAddClientModal = false; };

    $scope.openAddNoticeModal = function () { $scope.showAddNoticeModal = true; };
    $scope.closeAddNoticeModal = function () { $scope.showAddNoticeModal = false; };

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

    // KPI Metrics & CRM Core arrays
    $scope.stats = { active_cases: 0, total_clients: 0, upcoming_hearings: 0, pending_tasks: 0 };
    $scope.team = [];
    $scope.upcomingHearings = [];
    $scope.urgentTasks = [];

    // e-Courts Judgment Search & Landmark Database State
    $scope.showECourtsModal = false;
    $scope.eCourtsSearch = { query: '', category: '', court: '' };
    $scope.landmarkJudgments = [];
    $scope.eCourtsLoading = false;

    function formatApiUrl(url) {
        if (!url || !url.trim()) {
            return window.location.origin || 'http://localhost:5000';
        }
        let u = url.trim().replace(/\/+$/, '');
        if (!u.startsWith('http://') && !u.startsWith('https://')) {
            u = 'http://' + u;
        }
        try {
            const parts = u.split('/');
            const hostPort = parts[2] || '';
            // Only append port 5000 if it's a raw numeric IPv4 address without a port
            const isRawIpv4 = /^(\d{1,3}\.){3}\d{1,3}$/.test(hostPort);
            if (isRawIpv4 && !hostPort.includes(':')) {
                parts[2] = hostPort + ':5000';
                u = parts.join('/');
            }
        } catch (e) { }
        return u;
    }

    // Optional: set your deployed Render/Koyeb backend URL here so GitHub Pages connects automatically
    const DEFAULT_CLOUD_API_URL = 'https://law-firm-manager.onrender.com';

    function getApiBaseUrl() {
        const urlParams = new URLSearchParams(window.location.search);
        const apiParam = urlParams.get('api');
        if (apiParam && apiParam.trim()) {
            const formattedParam = formatApiUrl(apiParam);
            localStorage.setItem('apiBaseUrl', formattedParam);
            return formattedParam;
        }

        const storedUrl = localStorage.getItem('apiBaseUrl');
        if (storedUrl && storedUrl.trim() && !storedUrl.includes('10.106.') && !storedUrl.includes('192.168.1.37')) {
            return formatApiUrl(storedUrl);
        }

        const origin = window.location.origin || '';
        const isHostedWeb = origin && origin !== 'null' && (origin.startsWith('http://') || origin.startsWith('https://'));
        const isLocalHost = origin.includes('localhost') || origin.includes('127.0.0.1');

        if (DEFAULT_CLOUD_API_URL && !isLocalHost) {
            return formatApiUrl(DEFAULT_CLOUD_API_URL);
        }

        if (isHostedWeb) {
            return origin;
        }
        return 'http://localhost:5000';
    }

    $scope.apiBaseUrl = getApiBaseUrl();
    $scope.tempApiUrl = $scope.apiBaseUrl;
    let BASE_URL = $scope.apiBaseUrl;

    $scope.updateApiBaseUrl = function (newUrl) {
        if (newUrl && newUrl.trim()) {
            const formatted = formatApiUrl(newUrl);
            localStorage.setItem('apiBaseUrl', formatted);
        } else {
            localStorage.removeItem('apiBaseUrl');
        }
        $scope.apiBaseUrl = getApiBaseUrl();
        $scope.tempApiUrl = $scope.apiBaseUrl;
        BASE_URL = $scope.apiBaseUrl;
        $scope.checkServerStatus();
    };

    $scope.checkServerStatus = function () {
        $scope.serverStatus = "Testing connection...";
        $http.get(BASE_URL + '/api/status')
            .then(function (response) {
                $scope.serverStatus = response.data.message || "Server online.";
            })
            .catch(function (error) {
                const storedUrl = localStorage.getItem('apiBaseUrl');
                if (storedUrl && storedUrl.trim()) {
                    $scope.serverStatus = "Server offline.";
                    return;
                }
                const currentOrigin = (window.location.origin && window.location.origin !== 'null' && !window.location.origin.startsWith('file')) ? window.location.origin : null;
                const fallbacks = [currentOrigin, 'http://localhost:5000', 'http://127.0.0.1:5000'].filter(Boolean);
                let tried = 0;
                function tryNextFallback() {
                    if (tried >= fallbacks.length) {
                        $scope.serverStatus = "Server offline.";
                        return;
                    }
                    const altUrl = fallbacks[tried++];
                    if (altUrl === BASE_URL) {
                        tryNextFallback();
                        return;
                    }
                    $http.get(altUrl + '/api/status')
                        .then(function (res) {
                            localStorage.setItem('apiBaseUrl', altUrl);
                            $scope.apiBaseUrl = altUrl;
                            $scope.tempApiUrl = altUrl;
                            BASE_URL = altUrl;
                            $scope.serverStatus = res.data.message || "Server online.";
                        })
                        .catch(function () {
                            tryNextFallback();
                        });
                }
                tryNextFallback();
            });
    };

    // 1. Check Server Status
    $scope.checkServerStatus();

    // Helper to set headers
    function setAuthHeader(token) {
        if (token) {
            $http.defaults.headers.common['Authorization'] = 'Bearer ' + token;
        } else {
            delete $http.defaults.headers.common['Authorization'];
        }
    }

    function getLocalYMD(d) {
        if (!d) return "";
        const dateObj = new Date(d);
        const year = dateObj.getFullYear();
        const month = String(dateObj.getMonth() + 1).padStart(2, '0');
        const date = String(dateObj.getDate()).padStart(2, '0');
        return `${year}-${month}-${date}`;
    }

    $scope.newDate = new Date();
    $scope.getLocalYMD = getLocalYMD;

    $scope.loadTeamDirectory = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/users')
            .then(function (response) {
                $scope.team = response.data || [];
            })
            .catch(function (error) {
                console.warn("Could not fetch team directory:", error);
            });
        $scope.loadPendingApprovals();
    };

    // Check Auth Status on Load
    $scope.checkAuth = function () {
        const token = localStorage.getItem('lawFirmToken');
        if (token) {
            setAuthHeader(token);
            $http.get(BASE_URL + '/api/auth/me')
                .then(function (response) {
                    $scope.isAuthenticated = true;
                    $scope.currentUser = response.data;
                    // Load data now that we are authenticated
                    $scope.loadClients();
                    $scope.loadCases();
                    $scope.loadCalendarEvents(); // Fetch calendar events & focus widgets
                    $scope.loadDashboardStats(); // Fetch dashboard metrics
                    $scope.loadAnalytics();      // Fetch visual analytics details
                    $scope.loadTeamDirectory();  // Fetch team caseloads & pending approvals
                    $scope.loadLegalNotices();   // Fetch legal notices directory
                })
                .catch(function (error) {
                    console.error("Token validation failed, logging out...", error);
                    $scope.logout();
                });
        } else {
            $scope.isAuthenticated = false;
            $scope.currentUser = null;
        }
    };

    // Login Function
    $scope.login = function () {
        $scope.authError = "";
        $scope.authSuccess = "";
        $http.post(BASE_URL + '/api/auth/login', $scope.loginData)
            .then(function (response) {
                const token = response.data.token;
                localStorage.setItem('lawFirmToken', token);
                setAuthHeader(token);
                $scope.isAuthenticated = true;
                $scope.currentUser = response.data.user;
                $scope.loginData = {};
                $scope.loadClients();
                $scope.loadCases();
                $scope.loadCalendarEvents(); // Fetch calendar events & focus widgets
                $scope.loadDashboardStats(); // Fetch dashboard metrics
                $scope.loadAnalytics();      // Fetch visual analytics details
                $scope.loadTeamDirectory();  // Fetch team caseloads & pending approvals
                $scope.loadLegalNotices();   // Fetch legal notices directory
            })
            .catch(function (error) {
                if (error.data && error.data.message) {
                    $scope.authError = "🔒 " + error.data.message;
                } else {
                    $scope.authError = error.data && error.data.error ? error.data.error : "Login failed. Please check credentials.";
                }
            });
    };

    // Register Function
    $scope.register = function () {
        $scope.authError = "";
        $scope.authSuccess = "";
        $http.post(BASE_URL + '/api/auth/register', $scope.registerData)
            .then(function (response) {
                $scope.authSuccess = response.data.message || "Registration successful! Pending Senior Partner approval.";
                $scope.isLoginTab = true; // Switch to login tab
                $scope.loginData.email = $scope.registerData.email;
                $scope.registerData = { role: 'Advocate' };
            })
            .catch(function (error) {
                $scope.authError = error.data && error.data.error ? error.data.error : "Registration failed.";
            });
    };

    // Logout Function
    $scope.logout = function () {
        localStorage.removeItem('lawFirmToken');
        setAuthHeader(null);
        $scope.isAuthenticated = false;
        $scope.currentUser = null;
        $scope.clients = [];
        $scope.cases = [];
        $scope.calendar.events = [];
        $scope.calendar.days = [];
        $scope.team = [];
        $scope.upcomingHearings = [];
        $scope.urgentTasks = [];
    };

    // 2. Fetch All Clients Function
    $scope.loadClients = function () {
        $http.get(BASE_URL + '/api/clients')
            .then(function (response) {
                $scope.clients = response.data;
            })
            .catch(function (error) {
                console.error("Error fetching clients: ", error);
            });
    };

    // 3. Add Client Function
    $scope.addClient = function () {
        $scope.successMessage = "";
        $scope.errorMessage = "";

        $http.post(BASE_URL + '/api/clients', $scope.newClient)
            .then(function (response) {
                $scope.successMessage = response.data.message;
                $scope.newClient = {};
                $scope.loadClients();
                $scope.loadDashboardStats(); // Update clients count KPI
                $scope.loadAnalytics();      // Update dashboard analytics
            })
            .catch(function (error) {
                $scope.errorMessage = "Error adding client: " + (error.data && error.data.error ? error.data.error : "Unknown error");
            });
    };

    // 5. Fetch Cases
    $scope.loadCases = function () {
        $http.get(BASE_URL + '/api/cases')
            .then(function (response) {
                $scope.cases = response.data;
            })
            .catch(function (error) {
                console.error("Error fetching cases: ", error);
            });
    };

    // 6. Add Case Function
    $scope.addCase = function () {
        $scope.caseSuccessMessage = "";
        $scope.caseErrorMessage = "";

        const payload = angular.copy($scope.newCase);
        if (payload.filed_date) {
            payload.filed_date = getLocalYMD(payload.filed_date);
        }
        if (payload.next_hearing_date) {
            payload.next_hearing_date = getLocalYMD(payload.next_hearing_date);
        }

        $http.post(BASE_URL + '/api/cases', payload)
            .then(function (response) {
                $scope.caseSuccessMessage = response.data.message;
                $scope.newCase = {}; // Clear form
                $scope.loadCases();
                $scope.loadCalendarEvents(); // Update calendar with filing date
                $scope.loadDashboardStats(); // Update cases count KPI
                $scope.loadAnalytics();      // Update dashboard analytics
                $scope.loadTeamDirectory();  // Update team caseload
            })
            .catch(function (error) {
                $scope.caseErrorMessage = "Error adding case: " + (error.data && error.data.error ? error.data.error : "Unknown error");
            });
    };

    // --- CRM CORE STATS & DIRECTORY SERVICES ---
    $scope.loadDashboardStats = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/dashboard/stats')
            .then(function (response) {
                $scope.stats = response.data;
            })
            .catch(function (error) {
                console.error("Error loading dashboard stats:", error);
            });
    };

    $scope.loadTeamDirectory = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/users')
            .then(function (response) {
                $scope.team = response.data;
            })
            .catch(function (error) {
                console.error("Error loading team directory:", error);
            });
    };

    $scope.loadAnalytics = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/dashboard/analytics')
            .then(function (response) {
                $scope.analytics = response.data;
            })
            .catch(function (error) {
                console.error("Error loading analytics:", error);
            });
    };

    $scope.saveOpposingCounsel = function () {
        $http.put(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/opposing-counsel', {
            opposing_counsel_name: $scope.selectedCase.opposing_counsel_name,
            opposing_counsel_phone: $scope.selectedCase.opposing_counsel_phone,
            opposing_counsel_email: $scope.selectedCase.opposing_counsel_email,
            opposing_counsel_firm: $scope.selectedCase.opposing_counsel_firm,
            opposing_notes: $scope.selectedCase.opposing_notes
        })
            .then(function (response) {
                alert("Opposing counsel details saved successfully!");
                $scope.loadCases();
                $scope.loadAnalytics();
            })
            .catch(function (error) {
                alert("Error saving opposing counsel: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    $scope.triggerReminders = function () {
        $http.post(BASE_URL + '/api/dashboard/trigger-reminders', {})
            .then(function (response) {
                alert("Successfully scanned docket!\n" +
                    "- Hearings tomorrow: " + response.data.hearings_count + "\n" +
                    "- Tasks tomorrow: " + response.data.tasks_count + "\n\n" +
                    "Autogenerated reminders have been processed and logged in 'reminders_sent.log'.");
            })
            .catch(function (error) {
                alert("Error triggering reminders: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // File Preview Mode Controller
    $scope.previewFileObj = null;
    $scope.showPreviewModal = false;

    $scope.openPreview = function (file) {
        $scope.previewFileObj = file;
        $scope.showPreviewModal = true;
    };

    $scope.closePreview = function () {
        $scope.previewFileObj = null;
        $scope.showPreviewModal = false;
    };

    $scope.loadFocusWidgets = function () {
        const todayStr = getLocalYMD(new Date());

        // 1. Upcoming Hearings (today or future)
        $scope.upcomingHearings = $scope.calendar.events
            .filter(e => e.type === 'hearing' && e.date && getLocalYMD(e.date) >= todayStr)
            .sort((a, b) => new Date(a.date) - new Date(b.date))
            .slice(0, 5);

        // 2. Urgent Tasks (pending tasks)
        $scope.urgentTasks = $scope.calendar.events
            .filter(e => e.type === 'task' && e.status !== 'Completed')
            .sort((a, b) => new Date(a.date) - new Date(b.date))
            .slice(0, 5);
    };

    // --- CASE DETAILS & MEDIA MODAL LOGIC ---
    $scope.showCaseModal = false;
    $scope.selectedCase = null;
    $scope.caseNotes = [];
    $scope.caseFiles = [];
    $scope.caseTasks = [];
    $scope.uploading = false;
    $scope.uploadError = "";
    $scope.uploadSuccess = "";

    // CRM upgrades state
    $scope.activeModalTab = 'details'; // Toggles 'details' | 'files' | 'billing' | 'strategy'
    $scope.billingItems = [];
    $scope.expenseItems = [];
    $scope.billingTotal = 0;
    $scope.expensesTotal = 0;
    $scope.selectedFileName = "";

    // Case Strategy & Solver state
    $scope.activeStrategySubTab = 'theory';
    $scope.caseStrategy = {};
    $scope.casePrecedents = [];
    $scope.caseChronology = [];
    $scope.caseWitnesses = [];
    $scope.newPrecedent = { favorability: 'Favorable' };
    $scope.newChronology = { is_disputed: false };
    $scope.newWitness = { witness_type: 'Prosecution' };
    $scope.generatingStrategy = false;

    $scope.billingForm = { description: "", amount: "", billed_by: "" };
    $scope.expenseForm = { description: "", amount: "" };

    $scope.stages = ['Filing Stage', 'Admission Stage', 'Notice Stage', 'Pleadings', 'Evidence', 'Arguments', 'Judgment Stage'];
    $scope.isStageCompleted = function (stage) {
        if (!$scope.selectedCase || !$scope.selectedCase.current_stage) return false;
        const currentIdx = $scope.stages.indexOf($scope.selectedCase.current_stage);
        const stageIdx = $scope.stages.indexOf(stage);
        return stageIdx < currentIdx;
    };

    // Group models under modalState to prevent AngularJS ng-if child-scope isolation issues
    $scope.modalState = {
        editingDesc: false,
        tempDescription: "",
        newNoteText: "",
        fileCategory: "General"
    };

    // Open Modal and Load Details
    $scope.openCaseDetails = function (caseObj) {
        $scope.showCaseModal = true;
        $scope.uploadError = "";
        $scope.uploadSuccess = "";
        $scope.activeModalTab = 'details';
        $scope.activeStrategySubTab = 'theory';
        $scope.modalState.fileCategory = 'General';

        // Clear old details
        $scope.selectedCase = caseObj;
        $scope.modalState.tempDescription = caseObj.description || '';
        $scope.modalState.editingDesc = false;
        $scope.modalState.newNoteText = "";
        $scope.caseNotes = [];
        $scope.caseFiles = [];
        $scope.caseTasks = [];
        $scope.billingItems = [];
        $scope.expenseItems = [];
        $scope.billingTotal = 0;
        $scope.expensesTotal = 0;
        $scope.caseStrategy = {};
        $scope.casePrecedents = [];
        $scope.caseChronology = [];
        $scope.caseWitnesses = [];

        // Fetch official details
        $http.get(BASE_URL + '/api/cases/' + caseObj.case_id + '/details')
            .then(function (response) {
                $scope.selectedCase = response.data;
                $scope.modalState.tempDescription = response.data.description || '';
            })
            .catch(function (error) {
                console.error("Error loading case details:", error);
            });

        // Fetch notes
        $scope.loadCaseNotes(caseObj.case_id);

        // Fetch files
        $scope.loadCaseFiles(caseObj.case_id);

        // Fetch tasks
        $scope.loadCaseTasks(caseObj.case_id);

        // Fetch billing and expenses
        $scope.loadBillingAndExpenses(caseObj.case_id);

        // Fetch case strategy & solver resources
        $scope.loadCaseStrategy(caseObj.case_id);
    };

    $scope.closeCaseDetails = function () {
        $scope.showCaseModal = false;
        $scope.selectedCase = null;
        $scope.selectedFileName = "";
    };

    // Load notes
    $scope.loadCaseNotes = function (caseId) {
        $http.get(BASE_URL + '/api/cases/' + caseId + '/notes')
            .then(function (response) {
                $scope.caseNotes = response.data;
            })
            .catch(function (error) {
                console.error("Error fetching notes:", error);
            });
    };

    // Load files
    $scope.loadCaseFiles = function (caseId) {
        $http.get(BASE_URL + '/api/cases/' + caseId + '/files')
            .then(function (response) {
                $scope.caseFiles = response.data;
            })
            .catch(function (error) {
                console.error("Error fetching files:", error);
            });
    };

    // Load tasks
    $scope.loadCaseTasks = function (caseId) {
        $http.get(BASE_URL + '/api/cases/' + caseId + '/tasks')
            .then(function (response) {
                $scope.caseTasks = response.data;
            })
            .catch(function (error) {
                console.error("Error fetching case tasks:", error);
            });
    };

    // Load Billing & Expenses
    $scope.loadBillingAndExpenses = function (caseId) {
        $http.get(BASE_URL + '/api/cases/' + caseId + '/billing')
            .then(function (response) {
                $scope.billingItems = response.data.items;
                $scope.billingTotal = response.data.total;
            })
            .catch(function (error) {
                console.error("Error fetching billing logs:", error);
            });

        $http.get(BASE_URL + '/api/cases/' + caseId + '/expenses')
            .then(function (response) {
                $scope.expenseItems = response.data.items;
                $scope.expensesTotal = response.data.total;
            })
            .catch(function (error) {
                console.error("Error fetching expenses:", error);
            });
    };

    // Update case description
    $scope.saveDescription = function () {
        $http.put(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/description', {
            description: $scope.modalState.tempDescription
        })
            .then(function (response) {
                $scope.selectedCase.description = $scope.modalState.tempDescription;
                $scope.modalState.editingDesc = false;
                $scope.loadCases();
            })
            .catch(function (error) {
                alert("Error updating description: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Update Lead Attorney Allocation
    $scope.assignLeadAttorney = function (userId) {
        $http.put(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/assign', {
            lead_attorney_id: userId
        })
            .then(function (response) {
                $scope.loadCases();          // Refresh docket grid
                $scope.loadTeamDirectory();  // Refresh workload stats
                const user = $scope.team.find(u => u.user_id === parseInt(userId));
                if (user) {
                    $scope.selectedCase.lead_attorney_name = user.full_name;
                    $scope.selectedCase.lead_attorney_id = userId;
                } else {
                    $scope.selectedCase.lead_attorney_name = "None Assigned";
                    $scope.selectedCase.lead_attorney_id = null;
                }
            })
            .catch(function (error) {
                alert("Error assigning attorney: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Toggle Case Work Status (Active/Closed)
    $scope.toggleCaseStatus = function (status) {
        $http.put(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/status', {
            case_status: status
        })
            .then(function (response) {
                $scope.selectedCase.case_status = status;
                $scope.loadCases();          // Refresh docket
                $scope.loadDashboardStats(); // Refresh metrics count
                $scope.loadTeamDirectory();  // Refresh workloads
            })
            .catch(function (error) {
                alert("Error updating status: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Update Case Stage in Progress timeline
    $scope.setCaseStage = function (stageName) {
        $http.put(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/stage', {
            current_stage: stageName
        })
            .then(function (response) {
                $scope.selectedCase.current_stage = stageName;
                $scope.loadCases(); // Refresh docket stage tags
            })
            .catch(function (error) {
                alert("Error updating case stage: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Add note
    $scope.addNote = function () {
        if (!$scope.modalState.newNoteText.trim()) return;

        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/notes', {
            note_text: $scope.modalState.newNoteText,
            is_internal: !!$scope.modalState.newNoteIsInternal
        })
            .then(function (response) {
                const newNote = response.data.note;
                newNote.author_name = $scope.currentUser.full_name;
                $scope.caseNotes.unshift(newNote);
                $scope.modalState.newNoteText = "";
                $scope.modalState.newNoteIsInternal = false; // Reset checkbox after successful addition
            })
            .catch(function (error) {
                alert("Error adding note: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Toggle note edit mode
    $scope.startEditNote = function (note) {
        note.editing = true;
        note.tempText = note.note_text;
    };

    // Cancel note edit
    $scope.cancelEditNote = function (note) {
        note.editing = false;
    };

    // Save edited note
    $scope.saveEditNote = function (note) {
        if (!note.tempText.trim()) return;
        $http.put(BASE_URL + '/api/notes/' + note.note_id, {
            note_text: note.tempText
        })
            .then(function (response) {
                note.note_text = note.tempText;
                note.editing = false;
            })
            .catch(function (error) {
                alert("Error editing note: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Delete note
    $scope.deleteNote = function (note) {
        if (!confirm("Are you sure you want to delete this log entry?")) return;

        $http.delete(BASE_URL + '/api/notes/' + note.note_id)
            .then(function (response) {
                const index = $scope.caseNotes.indexOf(note);
                if (index > -1) {
                    $scope.caseNotes.splice(index, 1);
                }
            })
            .catch(function (error) {
                alert("Error deleting note: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Toggle Task Status (Checklist Checking)
    $scope.toggleTaskStatus = function (task) {
        if (!task || !task.task_id) {
            alert("Error: Task ID missing.");
            return;
        }
        const newStatus = task.status === 'Completed' ? 'Pending' : 'Completed';
        $http.put(BASE_URL + '/api/tasks/' + task.task_id + '/status', {
            status: newStatus
        })
            .then(function (response) {
                task.status = newStatus;
                $scope.loadCalendarEvents(); // Refresh home calendar & Focus sidebar
                $scope.loadDashboardStats(); // Refresh incomplete task counts KPI
                $scope.loadTeamDirectory();  // Refresh attorney workloads
                if ($scope.selectedCase && $scope.selectedCase.case_id) {
                    $scope.loadCaseTasks($scope.selectedCase.case_id); // Refresh modal checklist if case modal is open
                }
            })
            .catch(function (error) {
                alert("Error toggling task: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // --- CRM FINANCIAL SERVICES ---
    $scope.addBillingLog = function () {
        if (!$scope.billingForm.description || !$scope.billingForm.amount) return;

        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/billing', $scope.billingForm)
            .then(function (response) {
                $scope.billingForm = { description: "", amount: "", billed_by: "" };
                $scope.loadBillingAndExpenses($scope.selectedCase.case_id);
                $scope.loadClients();
            })
            .catch(function (error) {
                alert("Error adding billing log: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    $scope.deleteBillingLog = function (billingId) {
        if (!confirm("Remove this billing entry?")) return;
        $http.delete(BASE_URL + '/api/billing/' + billingId)
            .then(function (response) {
                $scope.loadBillingAndExpenses($scope.selectedCase.case_id);
                $scope.loadClients();
            })
            .catch(function (error) {
                alert("Error deleting billing entry: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    $scope.addExpenseLog = function () {
        if (!$scope.expenseForm.description || !$scope.expenseForm.amount) return;

        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/expenses', $scope.expenseForm)
            .then(function (response) {
                $scope.expenseForm = { description: "", amount: "" };
                $scope.loadBillingAndExpenses($scope.selectedCase.case_id);
                $scope.loadClients();
            })
            .catch(function (error) {
                alert("Error adding expense record: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    $scope.deleteExpenseLog = function (expenseId) {
        if (!confirm("Remove this case expense entry?")) return;
        $http.delete(BASE_URL + '/api/expenses/' + expenseId)
            .then(function (response) {
                $scope.loadBillingAndExpenses($scope.selectedCase.case_id);
                $scope.loadClients();
            })
            .catch(function (error) {
                alert("Error deleting expense log: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // --- CASE STRATEGY & SOLVER METHODS ---
    $scope.loadCaseStrategy = function (caseId) {
        if (!caseId) return;
        $http.get(BASE_URL + '/api/cases/' + caseId + '/strategy')
            .then(function (response) {
                $scope.caseStrategy = response.data || {};
            })
            .catch(function (err) {
                console.error("Error loading strategy:", err);
            });

        $http.get(BASE_URL + '/api/cases/' + caseId + '/precedents')
            .then(function (response) {
                $scope.casePrecedents = response.data || [];
            })
            .catch(function (err) {
                console.error("Error loading precedents:", err);
            });

        $http.get(BASE_URL + '/api/cases/' + caseId + '/chronology')
            .then(function (response) {
                $scope.caseChronology = response.data || [];
            })
            .catch(function (err) {
                console.error("Error loading chronology:", err);
            });

        $http.get(BASE_URL + '/api/cases/' + caseId + '/witnesses')
            .then(function (response) {
                $scope.caseWitnesses = response.data || [];
            })
            .catch(function (err) {
                console.error("Error loading witnesses:", err);
            });
    };

    $scope.saveCaseStrategy = function () {
        if (!$scope.selectedCase || !$scope.selectedCase.case_id) return;
        $http.put(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/strategy', $scope.caseStrategy)
            .then(function (response) {
                alert("Legal strategy saved successfully!");
            })
            .catch(function (err) {
                alert("Error saving strategy: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.generateAIStrategy = function () {
        if (!$scope.selectedCase || !$scope.selectedCase.case_id) return;
        $scope.generatingStrategy = true;
        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/strategy/generate', {})
            .then(function (response) {
                $scope.generatingStrategy = false;
                $scope.caseStrategy.theory_of_case = response.data.theory_of_case;
                $scope.caseStrategy.key_arguments = response.data.key_arguments;
                $scope.caseStrategy.weaknesses_risks = response.data.weaknesses_risks;
                $scope.caseStrategy.applicable_sections = response.data.applicable_sections;
                $scope.caseStrategy.ai_argument_summary = response.data.ai_argument_summary;
                alert("Smart Case Strategy & Argument Outline generated successfully!");
            })
            .catch(function (err) {
                $scope.generatingStrategy = false;
                alert("Error generating strategy outline: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.addPrecedent = function () {
        if (!$scope.newPrecedent || !$scope.newPrecedent.title) return;
        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/precedents', $scope.newPrecedent)
            .then(function (response) {
                $scope.newPrecedent = { favorability: 'Favorable' };
                $scope.loadCaseStrategy($scope.selectedCase.case_id);
            })
            .catch(function (err) {
                alert("Error adding precedent: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.deletePrecedent = function (prec) {
        if (!confirm("Remove precedent '" + prec.title + "'?")) return;
        $http.delete(BASE_URL + '/api/precedents/' + prec.precedent_id)
            .then(function (response) {
                $scope.loadCaseStrategy($scope.selectedCase.case_id);
            })
            .catch(function (err) {
                alert("Error deleting precedent: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.addChronology = function () {
        if (!$scope.newChronology || !$scope.newChronology.event_title) return;
        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/chronology', $scope.newChronology)
            .then(function (response) {
                $scope.newChronology = { is_disputed: false };
                $scope.loadCaseStrategy($scope.selectedCase.case_id);
            })
            .catch(function (err) {
                alert("Error adding chronology event: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.deleteChronology = function (item) {
        if (!confirm("Remove chronology event '" + item.event_title + "'?")) return;
        $http.delete(BASE_URL + '/api/chronology/' + item.chronology_id)
            .then(function (response) {
                $scope.loadCaseStrategy($scope.selectedCase.case_id);
            })
            .catch(function (err) {
                alert("Error deleting chronology event: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.addWitness = function () {
        if (!$scope.newWitness || !$scope.newWitness.witness_name) return;
        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/witnesses', $scope.newWitness)
            .then(function (response) {
                $scope.newWitness = { witness_type: 'Prosecution' };
                $scope.loadCaseStrategy($scope.selectedCase.case_id);
            })
            .catch(function (err) {
                alert("Error adding witness: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.deleteWitness = function (wit) {
        if (!confirm("Remove witness record for '" + wit.witness_name + "'?")) return;
        $http.delete(BASE_URL + '/api/witnesses/' + wit.witness_id)
            .then(function (response) {
                $scope.loadCaseStrategy($scope.selectedCase.case_id);
            })
            .catch(function (err) {
                alert("Error deleting witness: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    $scope.toggleClientPaymentStatus = function (client) {
        const newStatus = client.payment_status === 'Paid' ? 'Pending' : 'Paid';
        $http.put(BASE_URL + '/api/clients/' + client.client_id + '/payment-status', {
            payment_status: newStatus
        })
            .then(function (response) {
                client.payment_status = newStatus;
                $scope.loadClients();
            })
            .catch(function (error) {
                alert("Error updating client payment status: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // --- ADVOCATE ACCOUNT APPROVAL & PASSWORD RESET CONTROLLER ---
    $scope.showForgotPasswordModal = false;
    $scope.resetStep = 1;
    $scope.resetForm = { email: '', reset_pin: '', new_password: '' };
    $scope.resetLoading = false;
    $scope.resetMessage = '';
    $scope.resetError = '';
    $scope.demoPinNotice = '';
    $scope.pendingUsers = [];

    $scope.openForgotPasswordModal = function () {
        $scope.showForgotPasswordModal = true;
        $scope.resetStep = 1;
        $scope.resetForm = { email: '', reset_pin: '', new_password: '' };
        $scope.resetMessage = '';
        $scope.resetError = '';
        $scope.demoPinNotice = '';
    };

    $scope.closeForgotPasswordModal = function () {
        $scope.showForgotPasswordModal = false;
    };

    $scope.requestPasswordResetPin = function () {
        if (!$scope.resetForm.email) return;
        $scope.resetLoading = true;
        $scope.resetError = '';
        $scope.resetMessage = '';

        $http.post(BASE_URL + '/api/auth/forgot-password', { email: $scope.resetForm.email })
            .then(function (response) {
                $scope.resetLoading = false;
                $scope.resetMessage = response.data.message;
                if (response.data.reset_pin_demo) {
                    $scope.demoPinNotice = response.data.reset_pin_demo;
                }
                $scope.resetStep = 2;
            })
            .catch(function (error) {
                $scope.resetLoading = false;
                $scope.resetError = error.data && error.data.error ? error.data.error : "Failed to request reset PIN.";
            });
    };

    $scope.confirmPasswordReset = function () {
        if (!$scope.resetForm.email || !$scope.resetForm.reset_pin || !$scope.resetForm.new_password) return;
        $scope.resetLoading = true;
        $scope.resetError = '';

        $http.post(BASE_URL + '/api/auth/reset-password', $scope.resetForm)
            .then(function (response) {
                $scope.resetLoading = false;
                alert(response.data.message);
                $scope.closeForgotPasswordModal();
            })
            .catch(function (error) {
                $scope.resetLoading = false;
                $scope.resetError = error.data && error.data.error ? error.data.error : "Failed to reset password.";
            });
    };

    $scope.showApprovalsModal = false;
    $scope.approvalModalTab = 'pending';
    $scope.allUsersStatuses = [];

    $scope.openApprovalsModal = function () {
        $scope.showApprovalsModal = true;
        $scope.approvalModalTab = 'pending';
        $scope.loadPendingApprovals();
    };

    $scope.closeApprovalsModal = function () {
        $scope.showApprovalsModal = false;
    };

    $scope.loadAllUserStatuses = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/admin/all-user-statuses')
            .then(function (response) {
                $scope.allUsersStatuses = response.data.all_users || [];
                if ((!$scope.allUsersStatuses || $scope.allUsersStatuses.length === 0) && $scope.team && $scope.team.length > 0) {
                    $scope.allUsersStatuses = angular.copy($scope.team);
                }
            })
            .catch(function (error) {
                console.warn("Could not fetch admin user statuses, falling back to team directory:", error);
                if ($scope.team && $scope.team.length > 0) {
                    $scope.allUsersStatuses = angular.copy($scope.team);
                } else {
                    $http.get(BASE_URL + '/api/users')
                        .then(function (res) {
                            $scope.allUsersStatuses = res.data || [];
                        });
                }
            });
    };

    $scope.loadPendingApprovals = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/admin/pending-approvals')
            .then(function (response) {
                $scope.pendingUsers = response.data.pending_users || [];
            })
            .catch(function (error) {
                console.warn("Could not fetch pending approvals:", error);
            });

        $scope.loadAllUserStatuses();
    };

    $scope.showManageLawyersModal = false;

    $scope.openManageLawyersModal = function () {
        $scope.showManageLawyersModal = true;
        $scope.loadTeamDirectory();
        $scope.loadAllUserStatuses();
    };

    $scope.closeManageLawyersModal = function () {
        $scope.showManageLawyersModal = false;
    };

    $scope.processUserApproval = function (userId, action) {
        let actionLabel = 'Approve';
        let confirmText = "Approve this advocate account registration?";
        if (action === 'revoke') {
            actionLabel = 'Revoke Access & Block';
            confirmText = "Are you sure you want to REVOKE and BLOCK access for this advocate account? They will be immediately logged out and blocked from accessing the system.";
        } else if (action === 'reject') {
            actionLabel = 'Reject';
            confirmText = "Reject this advocate account registration?";
        }

        if (!confirm(confirmText)) return;

        $http.post(BASE_URL + '/api/admin/users/' + userId + '/approval', { action: action })
            .then(function (response) {
                alert(response.data.message);
                $scope.loadPendingApprovals();
                $scope.loadAllUserStatuses();
                $scope.loadTeamDirectory();
            })
            .catch(function (error) {
                alert("Error processing account status: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    $scope.updateUserRole = function (userId, newRole) {
        if (!newRole) return;
        $http.post(BASE_URL + '/api/admin/users/' + userId + '/role', { role: newRole })
            .then(function (response) {
                alert(response.data.message);
                $scope.loadAllUserStatuses();
                $scope.loadTeamDirectory();
            })
            .catch(function (error) {
                alert("Error updating advocate role: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // --- DYNAMIC USER PROFILE & LAWYER EDIT CONTROLLER ---
    $scope.showProfileModal = false;
    $scope.profileForm = { full_name: '', email: '', phone: '', password: '', confirm_password: '' };
    $scope.profileMessage = '';
    $scope.profileError = '';

    $scope.openProfileModal = function () {
        if (!$scope.currentUser) return;
        $scope.profileForm = {
            full_name: $scope.currentUser.full_name || '',
            email: $scope.currentUser.email || '',
            phone: $scope.currentUser.phone || '',
            password: '',
            confirm_password: ''
        };
        $scope.profileMessage = '';
        $scope.profileError = '';
        $scope.showProfileModal = true;
    };

    $scope.closeProfileModal = function () {
        $scope.showProfileModal = false;
    };

    $scope.updateOwnProfile = function () {
        $scope.profileMessage = '';
        $scope.profileError = '';

        if ($scope.profileForm.password && $scope.profileForm.password !== $scope.profileForm.confirm_password) {
            $scope.profileError = "Passwords do not match!";
            return;
        }

        $http.put(BASE_URL + '/api/auth/profile', {
            full_name: $scope.profileForm.full_name,
            email: $scope.profileForm.email,
            phone: $scope.profileForm.phone,
            password: $scope.profileForm.password || ''
        })
            .then(function (response) {
                $scope.profileMessage = response.data.message || "Profile updated successfully!";
                if (response.data.user) {
                    $scope.currentUser = response.data.user;
                }
                $scope.profileForm.password = '';
                $scope.profileForm.confirm_password = '';
                $scope.loadTeamDirectory();
            })
            .catch(function (error) {
                $scope.profileError = error.data && error.data.error ? error.data.error : "Error updating profile.";
            });
    };

    $scope.updateLawyerFullDetails = function (user) {
        if (!user || !user.user_id) return;
        $http.put(BASE_URL + '/api/admin/users/' + user.user_id + '/update', {
            full_name: user.full_name,
            email: user.email,
            phone: user.phone,
            role: user.role,
            approval_status: user.approval_status || 'Approved'
        })
            .then(function (response) {
                alert(response.data.message);
                $scope.loadAllUserStatuses();
                $scope.loadTeamDirectory();
            })
            .catch(function (error) {
                alert("Error updating lawyer details: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // --- LEGAL NOTICES MANAGEMENT CONTROLLER ---
    $scope.legalNotices = [];
    $scope.newNotice = {
        client_name: '',
        respondent_name: '',
        notice_date: getLocalYMD(new Date()),
        tracking_number: ''
    };
    $scope.noticeSubmitting = false;

    $scope.loadLegalNotices = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/legal-notices')
            .then(function (response) {
                $scope.legalNotices = response.data || [];
            })
            .catch(function (error) {
                console.warn("Could not fetch legal notices:", error);
            });
    };

    $scope.addLegalNotice = function () {
        if (!$scope.newNotice.client_name || !$scope.newNotice.respondent_name || !$scope.newNotice.notice_date) {
            alert("Please fill in Client Name, Respondent Name, and Notice Date.");
            return;
        }

        $scope.noticeSubmitting = true;
        const formattedNoticeDate = getLocalYMD($scope.newNotice.notice_date) || $scope.newNotice.notice_date;
        const formData = new FormData();
        formData.append('client_name', $scope.newNotice.client_name);
        formData.append('respondent_name', $scope.newNotice.respondent_name);
        formData.append('notice_date', formattedNoticeDate);
        formData.append('tracking_number', $scope.newNotice.tracking_number || '');

        const fileInput = document.getElementById('noticeFileInput');
        if (fileInput && fileInput.files && fileInput.files[0]) {
            formData.append('document', fileInput.files[0]);
        }

        const token = localStorage.getItem('lawFirmToken');
        fetch(BASE_URL + '/api/legal-notices', {
            method: 'POST',
            headers: {
                'Authorization': 'Bearer ' + token,
                'ngrok-skip-browser-warning': 'true'
            },
            body: formData
        })
            .then(res => res.json())
            .then(data => {
                $scope.$apply(function () {
                    $scope.noticeSubmitting = false;
                    if (data.error) {
                        alert("Error: " + data.error);
                    } else {
                        alert(data.message || "Legal notice recorded successfully!");
                        $scope.newNotice = {
                            client_name: '',
                            respondent_name: '',
                            notice_date: getLocalYMD(new Date()),
                            tracking_number: ''
                        };
                        if (fileInput) fileInput.value = '';
                        $scope.loadLegalNotices();
                    }
                });
            })
            .catch(err => {
                $scope.$apply(function () {
                    $scope.noticeSubmitting = false;
                    alert("Failed to dispatch legal notice: " + err);
                });
            });
    };

    $scope.deleteLegalNotice = function (noticeId) {
        if (!confirm("Are you sure you want to delete this legal notice record?")) return;
        $http.delete(BASE_URL + '/api/legal-notices/' + noticeId)
            .then(function (response) {
                alert(response.data.message);
                $scope.loadLegalNotices();
            })
            .catch(function (error) {
                alert("Error deleting notice: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    $scope.trackIndiaPost = function (trackingNumber) {
        if (!trackingNumber) {
            alert("No India Post Tracking Number provided for this legal notice.");
            return;
        }
        if (navigator.clipboard) {
            navigator.clipboard.writeText(trackingNumber);
        }
        alert("📋 India Post Consignment No. (" + trackingNumber + ") copied to your clipboard!\nOpening official India Post Tracking Portal...");
        window.open('https://www.indiapost.gov.in/#trackandtrace', '_blank');
    };

    // e-Courts Judgment Search & Landmark Database Scope Functions
    $scope.openECourtsModal = function (initialQuery) {
        $scope.showECourtsModal = true;
        if (initialQuery) {
            $scope.eCourtsSearch.query = initialQuery;
        }
        $scope.searchECourtsJudgments(true);
    };

    $scope.searchJudgments = function (query) {
        $scope.openECourtsModal(query);
    };

    $scope.closeECourtsModal = function () {
        $scope.showECourtsModal = false;
    };

    let searchDebounceTimer = null;
    let currentSearchRequestId = 0;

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

            let url = BASE_URL + '/api/ecourts/landmark-judgments?q=' + encodeURIComponent(q) +
                '&category=' + encodeURIComponent(cat) +
                '&court=' + encodeURIComponent(crt);

            $http.get(url)
                .then(function (response) {
                    if (thisRequestId === currentSearchRequestId) {
                        $scope.eCourtsLoading = false;
                        $scope.landmarkJudgments = response.data.results || [];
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

    $scope.launchOfficialECourtsPortal = function (query) {
        const searchTerm = query || ($scope.eCourtsSearch ? $scope.eCourtsSearch.query : '') || "Cheque Bounce 138 NI Act";
        if (navigator.clipboard) {
            navigator.clipboard.writeText(searchTerm).then(function () {
                alert("Search phrase \"" + searchTerm + "\" copied to clipboard!\nOpening official e-Courts judgment search portal...");
                window.open("https://judgments.ecourts.gov.in/pdfsearch/index.php", "_blank");
            }).catch(function () {
                window.open("https://judgments.ecourts.gov.in/pdfsearch/index.php", "_blank");
            });
        } else {
            window.open("https://judgments.ecourts.gov.in/pdfsearch/index.php", "_blank");
        }
    };

    $scope.importLandmarkToActiveCase = function (landmark) {
        if (!$scope.selectedCase || !$scope.selectedCase.case_id) {
            alert("Please open an active case from the docket first to import this precedent.");
            return;
        }

        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/import-landmark-precedent', landmark)
            .then(function (response) {
                alert("Precedent \"" + landmark.title + "\" imported successfully into Case #" + $scope.selectedCase.case_id + "!");
                $scope.loadCaseStrategy($scope.selectedCase.case_id);
            })
            .catch(function (err) {
                alert("Error importing precedent: " + (err.data && err.data.error ? err.data.error : "Unknown error"));
            });
    };

    // Client communication notice templates generator
    $scope.copyNoticeText = function (type) {
        let text = "";
        const clientName = $scope.selectedCase.client_name;
        const caseTitle = $scope.selectedCase.case_title;
        const caseId = $scope.selectedCase.case_id;
        const cnrNum = $scope.selectedCase.cnr_number;
        let caseNumStr = caseId ? `Case #${caseId}` : '';
        if (cnrNum) {
            caseNumStr = caseNumStr ? `${caseNumStr} (CNR: ${cnrNum})` : `CNR: ${cnrNum}`;
        }
        const caseDisplay = caseNumStr ? `${caseTitle} [${caseNumStr}]` : caseTitle;
        const leadCounsel = $scope.selectedCase.lead_attorney_name || "Assigned Counsel";
        const court = $scope.selectedCase.court_name || "Jurisdiction Court";

        if (type === 'hearing') {
            // Find next hearing from case tasks or calendar events
            const nextHearing = $scope.calendar.events.find(e => e.type === 'hearing' && e.case_id === $scope.selectedCase.case_id);
            const hDate = nextHearing ? new Date(nextHearing.date).toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' }) : "[Hearing Date]";
            const hPurpose = nextHearing ? nextHearing.purpose : "Hearing Case Stage";

            text = `Dear ${clientName},\n\nPlease be informed that the next hearing date for your case "${caseDisplay}" is scheduled on ${hDate} at the ${court}.\nPurpose: ${hPurpose}.\n\nPlease coordinate with ${leadCounsel}.\n\nBest Regards,\nAdv. Omkar M. Tak (B.A., LL.B.)\nAdvocate Bombay High Court\nOffice 12, 2nd Floor, Prakash Chamber, Fort, Mumbai\nMob: +919593080808 | Email: adv.omkarmtak08@gmail.com`;
        } else if (type === 'dues') {
            const billTotal = parseFloat($scope.billingTotal).toFixed(2);
            const expTotal = parseFloat($scope.expensesTotal).toFixed(2);
            const totalDues = (parseFloat($scope.billingTotal) + parseFloat($scope.expensesTotal)).toFixed(2);

            text = `Dear ${clientName},\n\nWe have compiled your matter invoice ledger details for case "${caseDisplay}".\n- Billed Professional Fees: ₹${billTotal}\n- Disbursements & Court Costs: ₹${expTotal}\n- Total Outstanding Balance: ₹${totalDues}\n\nPlease review and settle the pending payment at your earliest convenience.\n\nBest Regards,\nAdv. Omkar M. Tak (B.A., LL.B.)\nAdvocate Bombay High Court\nOffice 12, 2nd Floor, Prakash Chamber, Fort, Mumbai\nMob: +919593080808 | Email: adv.omkarmtak08@gmail.com`;
        }

        if (text) {
            navigator.clipboard.writeText(text).then(function () {
                alert("Client Notice text copied to your clipboard! You can paste it into an email or SMS.");
            }, function (err) {
                alert("Could not copy text automatically: " + err);
            });
        }
    };

    // Trigger printing of modal invoice layout
    $scope.printInvoice = function () {
        document.body.classList.add('print-invoice');
        window.print();
        document.body.classList.remove('print-invoice');
    };

    // Trigger printing of case brief report (excluding internal strategy logs)
    $scope.printCaseBrief = function () {
        document.body.classList.add('print-brief');
        window.print();
        document.body.classList.remove('print-brief');
    };

    $scope.onFileSelect = function (input) {
        if (input.files && input.files.length > 0) {
            $scope.selectedFileName = input.files[0].name;
        } else {
            $scope.selectedFileName = "";
        }
        $scope.$apply();
    };

    // File Upload Handler
    $scope.uploadFile = function () {
        const fileInput = document.getElementById('caseFileInput');
        if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
            $scope.uploadError = "Please select a file first.";
            return;
        }

        const file = fileInput.files[0];
        const formData = new FormData();
        formData.append('file', file);
        formData.append('category', $scope.modalState.fileCategory);

        $scope.uploading = true;
        $scope.uploadError = "";
        $scope.uploadSuccess = "";

        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/files', formData, {
            transformRequest: angular.identity,
            headers: { 'Content-Type': undefined }
        })
            .then(function (response) {
                $scope.uploadSuccess = "File uploaded successfully under " + $scope.modalState.fileCategory + "!";
                fileInput.value = ""; // Clear input selection
                $scope.selectedFileName = ""; // Clear name preview
                $scope.modalState.fileCategory = 'General'; // Reset tag
                $scope.loadCaseFiles($scope.selectedCase.case_id);
            })
            .catch(function (error) {
                $scope.uploadError = error.data && error.data.error ? error.data.error : "Upload failed.";
            })
            .finally(function () {
                $scope.uploading = false;
            });
    };

    // Secure URL Generator
    $scope.getFileUrl = function (file) {
        if (!file) return '';
        const url = BASE_URL + '/api/files/' + file.file_id + '?token=' + localStorage.getItem('lawFirmToken');
        return $sce.trustAsResourceUrl(url);
    };

    // Copy CNR to clipboard and redirect to official e-Courts search page
    $scope.trackCNR = function (cnr) {
        if (cnr && cnr !== 'search') {
            navigator.clipboard.writeText(cnr).then(function () {
                $scope.uploadSuccess = "CNR '" + cnr + "' copied to clipboard! Opening e-Courts portal...";
                $scope.uploadError = "";
                $scope.$apply();

                setTimeout(function () {
                    $scope.uploadSuccess = "";
                    $scope.$apply();
                }, 4000);

                window.open("https://services.ecourts.gov.in/ecourtindia_v6/", "_blank");
            }).catch(function () {
                window.open("https://services.ecourts.gov.in/ecourtindia_v6/", "_blank");
            });
        } else {
            window.open("https://services.ecourts.gov.in/ecourtindia_v6/", "_blank");
        }
    };

    // Copy CNR to clipboard and redirect to official e-Courts Judgment Search portal
    $scope.searchJudgments = function (cnr) {
        if (cnr) {
            navigator.clipboard.writeText(cnr).then(function () {
                $scope.uploadSuccess = "CNR '" + cnr + "' copied to clipboard! Opening e-Courts Judgment Search Portal...";
                $scope.uploadError = "";
                $scope.$apply();

                setTimeout(function () {
                    $scope.uploadSuccess = "";
                    $scope.$apply();
                }, 4000);

                window.open("https://judgments.ecourts.gov.in/pdfsearch/index.php", "_blank");
            }).catch(function () {
                window.open("https://judgments.ecourts.gov.in/pdfsearch/index.php", "_blank");
            });
        } else {
            window.open("https://judgments.ecourts.gov.in/pdfsearch/index.php", "_blank");
        }
    };

    // Copy CNR to clipboard and redirect to official Bombay High Court portal
    $scope.openBombayHighCourt = function (cnr) {
        if (cnr) {
            navigator.clipboard.writeText(cnr).then(function () {
                $scope.uploadSuccess = "CNR '" + cnr + "' copied to clipboard! Opening Bombay High Court Portal...";
                $scope.uploadError = "";
                $scope.$apply();

                setTimeout(function () {
                    $scope.uploadSuccess = "";
                    $scope.$apply();
                }, 4000);

                window.open("https://bombayhighcourt.gov.in/bhc/", "_blank");
            }).catch(function () {
                window.open("https://bombayhighcourt.gov.in/bhc/", "_blank");
            });
        } else {
            window.open("https://bombayhighcourt.gov.in/bhc/", "_blank");
        }
    };

    // --- SMART CALENDAR LOGIC ---
    $scope.calendar = {
        currentMonth: new Date(),
        days: [],
        events: [],
        selectedEvents: [],
        selectedDate: null,
        monthName: ""
    };

    $scope.calendarForm = {
        hearing_date: "",
        purpose: "",
        task_title: "",
        task_due_date: "",
        task_assigned_to: ""
    };

    $scope.loadCalendarEvents = function () {
        if (!$scope.isAuthenticated) return;
        $http.get(BASE_URL + '/api/calendar/events')
            .then(function (response) {
                $scope.calendar.events = response.data;
                $scope.generateCalendar();
                $scope.loadFocusWidgets(); // Refresh focus sidebars
            })
            .catch(function (error) {
                console.error("Error loading calendar events:", error);
            });
    };

    $scope.generateCalendar = function () {
        const date = $scope.calendar.currentMonth;
        const year = date.getFullYear();
        const month = date.getMonth();

        $scope.calendar.monthName = date.toLocaleString('default', { month: 'long', year: 'numeric' });

        const firstDayIndex = new Date(year, month, 1).getDay();
        const lastDay = new Date(year, month + 1, 0).getDate();
        const prevLastDay = new Date(year, month, 0).getDate();

        const days = [];

        // 1. Padding previous month
        for (let i = firstDayIndex; i > 0; i--) {
            const dayDate = new Date(year, month - 1, prevLastDay - i + 1);
            days.push({
                date: dayDate,
                dayNum: prevLastDay - i + 1,
                isCurrentMonth: false,
                events: []
            });
        }

        // 2. Days of current month
        for (let i = 1; i <= lastDay; i++) {
            const dayDate = new Date(year, month, i);
            days.push({
                date: dayDate,
                dayNum: i,
                isCurrentMonth: true,
                events: []
            });
        }

        // 3. Padding next month
        const remainingCells = 42 - days.length;
        for (let i = 1; i <= remainingCells; i++) {
            const dayDate = new Date(year, month + 1, i);
            days.push({
                date: dayDate,
                dayNum: i,
                isCurrentMonth: false,
                events: []
            });
        }

        // 4. Map events to days
        days.forEach(day => {
            const dayStr = getLocalYMD(day.date);
            day.events = $scope.calendar.events.filter(e => {
                if (!e.date) return false;
                const eventDayStr = getLocalYMD(e.date);
                return eventDayStr === dayStr;
            });
            day.hasEvents = day.events.length > 0;
        });

        $scope.calendar.days = days;

        // Auto-select today or keep selection
        const todayStr = getLocalYMD(new Date());
        const selectedOrToday = $scope.calendar.selectedDate ? getLocalYMD($scope.calendar.selectedDate) : todayStr;

        const activeDay = days.find(d => d.isCurrentMonth && getLocalYMD(d.date) === selectedOrToday);
        if (activeDay) {
            $scope.selectDate(activeDay);
        } else if (days.length > 0) {
            const firstCurrent = days.find(d => d.isCurrentMonth && d.dayNum === 1);
            if (firstCurrent) $scope.selectDate(firstCurrent);
        }
    };

    $scope.selectDate = function (day) {
        $scope.calendar.selectedDate = day.date;
        $scope.calendar.selectedEvents = day.events;

        $scope.calendar.days.forEach(d => {
            d.isActive = d.date.getTime() === day.date.getTime();
        });
    };

    $scope.prevMonth = function () {
        $scope.calendar.currentMonth.setMonth($scope.calendar.currentMonth.getMonth() - 1);
        $scope.generateCalendar();
    };

    $scope.nextMonth = function () {
        $scope.calendar.currentMonth.setMonth($scope.calendar.currentMonth.getMonth() + 1);
        $scope.generateCalendar();
    };

    // Add hearing date event
    $scope.addHearing = function () {
        if (!$scope.calendarForm.hearing_date) return;

        const formattedDate = getLocalYMD($scope.calendarForm.hearing_date);

        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/hearings', {
            hearing_date: formattedDate,
            purpose: $scope.calendarForm.purpose
        })
            .then(function (response) {
                alert("Hearing date added to calendar!");
                $scope.calendarForm.hearing_date = "";
                $scope.calendarForm.purpose = "";
                $scope.loadCalendarEvents(); // Refresh homepage calendar & sidebar
                $scope.loadDashboardStats(); // Refresh hearings count KPI
            })
            .catch(function (error) {
                alert("Error adding hearing: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Add task deadline event
    $scope.addTask = function () {
        if (!$scope.calendarForm.task_title || !$scope.calendarForm.task_due_date) return;

        const formattedDate = getLocalYMD($scope.calendarForm.task_due_date);

        $http.post(BASE_URL + '/api/cases/' + $scope.selectedCase.case_id + '/tasks', {
            title: $scope.calendarForm.task_title,
            due_date: formattedDate,
            assigned_to: $scope.calendarForm.task_assigned_to
        })
            .then(function (response) {
                alert("Task deadline added to calendar!");
                $scope.calendarForm.task_title = "";
                $scope.calendarForm.task_due_date = "";
                $scope.calendarForm.task_assigned_to = "";
                $scope.loadCalendarEvents(); // Refresh homepage calendar & focus list
                $scope.loadCaseTasks($scope.selectedCase.case_id); // Refresh modal checklist
                $scope.loadDashboardStats(); // Refresh pending tasks count KPI
                $scope.loadTeamDirectory();  // Refresh workloads
            })
            .catch(function (error) {
                alert("Error adding task: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // Date checker for visual calendar today-badge
    $scope.todayString = new Date().toDateString();

    // --- PROFILE EDIT SERVICE ---
    $scope.showProfileModal = false;
    $scope.profileForm = {};
    $scope.profileError = "";
    $scope.profileSuccess = "";

    $scope.openProfileModal = function () {
        $scope.profileForm = {
            full_name: $scope.currentUser.full_name,
            email: $scope.currentUser.email,
            phone: $scope.currentUser.phone,
            role: $scope.currentUser.role,
            password: ""
        };
        $scope.profileError = "";
        $scope.profileSuccess = "";
        $scope.showProfileModal = true;
    };

    $scope.closeProfileModal = function () {
        $scope.showProfileModal = false;
    };

    $scope.saveProfile = function () {
        $scope.profileError = "";
        $scope.profileSuccess = "";

        $http.put(BASE_URL + '/api/auth/profile', $scope.profileForm)
            .then(function (response) {
                $scope.profileSuccess = "Profile updated successfully!";
                $scope.currentUser = response.data.user;
                $scope.loadTeamDirectory();  // Refresh directory to reflect updated info

                setTimeout(function () {
                    $scope.$apply(function () {
                        $scope.showProfileModal = false;
                    });
                }, 1200);
            })
            .catch(function (error) {
                $scope.profileError = error.data && error.data.error ? error.data.error : "Failed to update profile.";
            });
    };

    // --- LIGHT/DARK THEME CONTROLLER ---
    // Default to obsidian dark mode unless light is explicitly set
    $scope.isLightTheme = localStorage.getItem('theme') === 'light';
    if ($scope.isLightTheme) {
        document.body.classList.add('light-theme');
        document.body.classList.remove('dark-theme');
    } else {
        document.body.classList.add('dark-theme');
        document.body.classList.remove('light-theme');
    }

    $scope.toggleTheme = function () {
        $scope.isLightTheme = !$scope.isLightTheme;
        if ($scope.isLightTheme) {
            document.body.classList.add('light-theme');
            document.body.classList.remove('dark-theme');
            localStorage.setItem('theme', 'light');
        } else {
            document.body.classList.add('dark-theme');
            document.body.classList.remove('light-theme');
            localStorage.setItem('theme', 'dark');
        }
    };


    // --- CLIENT SELF-SERVICE PORTAL ---
    $scope.isClientPortalView = false;
    $scope.portalData = null;

    $scope.checkPortalURL = function () {
        const urlParams = new URLSearchParams(window.location.search);
        const portalToken = urlParams.get('portal_token');
        if (portalToken) {
            $scope.isClientPortalView = true;
            $scope.loadClientPortal(portalToken);
        }
    };

    $scope.loadClientPortal = function (token) {
        $http.get(BASE_URL + '/api/client-portal/' + token)
            .then(function (response) {
                $scope.portalData = response.data;
            })
            .catch(function (error) {
                alert("Error loading client portal: " + (error.data && error.data.error ? error.data.error : "Invalid portal link"));
            });
    };

    $scope.copyClientPortalLink = function (client) {
        if (!client || !client.client_id) return;
        $http.get(BASE_URL + '/api/clients/' + client.client_id + '/portal-link')
            .then(function (response) {
                const token = response.data.portal_token;
                let link = window.location.origin + window.location.pathname + '?portal_token=' + token;
                if (BASE_URL && BASE_URL !== window.location.origin) {
                    link += '&api=' + encodeURIComponent(BASE_URL);
                }
                navigator.clipboard.writeText(link).then(function () {
                    alert("Client Portal link copied to clipboard!\n\nLink: " + link + "\n\nYou can send this link directly to the client.");
                }, function (err) {
                    prompt("Copy Client Portal Link:", link);
                });
            })
            .catch(function (error) {
                alert("Error getting client portal link: " + (error.data && error.data.error ? error.data.error : "Unknown error"));
            });
    };

    // --- VOICE DICTATION & RECORDING ---
    $scope.isDictating = false;
    let recognition = null;

    $scope.toggleDictation = function () {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {
            alert("Speech recognition is not supported in your web browser. Please use Google Chrome or MS Edge.");
            return;
        }

        if ($scope.isDictating && recognition) {
            recognition.stop();
            $scope.isDictating = false;
            return;
        }

        recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = 'en-US';

        recognition.onstart = function () {
            $scope.$apply(function () {
                $scope.isDictating = true;
            });
        };

        recognition.onresult = function (event) {
            let finalTranscript = '';
            for (let i = event.resultIndex; i < event.results.length; ++i) {
                if (event.results[i].isFinal) {
                    finalTranscript += event.results[i][0].transcript;
                }
            }
            if (finalTranscript) {
                $scope.$apply(function () {
                    $scope.modalState.newNoteText = ($scope.modalState.newNoteText ? $scope.modalState.newNoteText + " " : "") + finalTranscript;
                });
            }
        };

        recognition.onerror = function (event) {
            console.error("Speech recognition error:", event.error);
            $scope.$apply(function () {
                $scope.isDictating = false;
            });
        };

        recognition.onend = function () {
            $scope.$apply(function () {
                $scope.isDictating = false;
            });
        };

        recognition.start();
    };

    // --- DOCUMENT PREVIEWER CONTROLLER ---
    $scope.showPreviewModal = false;
    $scope.previewFileObj = null;

    $scope.openPreview = function (fileObj) {
        if (!fileObj) return;
        $scope.previewFileObj = fileObj;
        $scope.showPreviewModal = true;
    };

    $scope.closePreview = function () {
        $scope.showPreviewModal = false;
        $scope.previewFileObj = null;
    };

    $scope.getFileUrl = function (fileObj) {
        if (!fileObj || !fileObj.file_id) return "";
        const token = localStorage.getItem('lawFirmToken');
        let url = BASE_URL + '/api/files/' + fileObj.file_id;
        if (token) {
            url += '?token=' + encodeURIComponent(token);
        }
        return $sce.trustAsResourceUrl(url);
    };

    $scope.isPdfFile = function (fileObj) {
        if (!fileObj || !fileObj.file_name) return false;
        return fileObj.file_type === 'document' && fileObj.file_name.toLowerCase().endsWith('.pdf');
    };

    $scope.isWordFile = function (fileObj) {
        if (!fileObj || !fileObj.file_name) return false;
        return fileObj.file_type === 'document' && !fileObj.file_name.toLowerCase().endsWith('.pdf');
    };



    // Check for client portal parameter on startup
    $scope.checkPortalURL();

    // Run auth check on initialization
    $scope.checkAuth();
});