# Opens the workbook in desktop Excel, recalculates it and saves the values. Windows with Excel only.
$path = (Resolve-Path "$PSScriptRoot\..\model\bridge_business_case.xlsx").Path
$excel = New-Object -ComObject Excel.Application
$excel.DisplayAlerts = $false
try {
    $book = $excel.Workbooks.Open($path)
    $excel.CalculateFull()
    $book.RemovePersonalInformation = $true
    $book.Save()
    $book.Close($false)
} finally {
    $excel.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
}
