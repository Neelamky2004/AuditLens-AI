$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory models -Force|Out-Null
function Save-AuditLensModel($url,$name,$bytes,$sha){
 $file=Join-Path "$PWD\models" $name
 if(!(Test-Path $file)){
 curl.exe -fsSL --proto '=https' --proto-redir '=https' --max-filesize $bytes --retry 2 -o "$file.tmp" $url
 if($LASTEXITCODE -ne 0){throw "download failed: $name"}
 if((Get-Item "$file.tmp").Length -ne $bytes -or ($sha -and (Get-FileHash "$file.tmp").Hash -ne $sha)){throw "invalid file: $name"}
 Rename-Item -LiteralPath "$file.tmp" -NewName $name
 }
 if((Get-Item $file).Length -ne $bytes -or ($sha -and (Get-FileHash $file).Hash -ne $sha)){throw "check $name"}
 "$name verified"
}
$mini='https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9'
Save-AuditLensModel "$mini/tokenizer.json" 'tokenizer.json' 711661 'da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0'
Save-AuditLensModel "$mini/onnx/model_quantized.onnx" 'mini.onnx' 22972370 'afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1'
Save-AuditLensModel 'https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf' 'qwen.gguf' 491400032 '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
