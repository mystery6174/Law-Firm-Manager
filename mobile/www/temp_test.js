function test() {
    $scope.getFileUrl = function (fileObj) {
        if (!fileObj || !fileObj.file_id) return "";
        return $sce.trustAsResourceUrl(BASE_URL + '/api/files/' + fileObj.file_id);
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
}