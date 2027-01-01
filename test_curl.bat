@echo off
set /p KEY=<.env
set KEY=%KEY:ZAI_API_KEY=%
set KEY=%KEY: =%

echo === Test 1: z.ai (international) ===
curl -s -X POST "https://api.z.ai/api/paas/v4/chat/completions" ^
  -H "Authorization: Bearer %KEY%" ^
  -H "Content-Type: application/json" ^
  -d "{\"model\":\"glm-4.5-flash\",\"messages\":[{\"role\":\"user\",\"content\":\"say hi\"}]}"

echo.
echo === Test 2: bigmodel.cn (China) ===
curl -s -X POST "https://open.bigmodel.cn/api/paas/v4/chat/completions" ^
  -H "Authorization: Bearer %KEY%" ^
  -H "Content-Type: application/json" ^
  -d "{\"model\":\"glm-4.5-flash\",\"messages\":[{\"role\":\"user\",\"content\":\"say hi\"}]}"

echo.
pause