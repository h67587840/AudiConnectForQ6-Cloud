# RS Sport 數位座艙

新增 rssport 視覺主題（右上角帳號選單 → RS 運動座艙）。新使用者預設採用 RS Sport；原有儲存的主題偏好仍保留。

黑紅碳纖維背景、雙環儀表、斜體數字、紅色導覽與快捷控制。電池環形刻度為真實 SOC；續航儀表為裝飾刻度而非百分比。較舊、未知或低電量狀態沿用既有辨識邏輯。RS Sport 只是網頁介面主題，不會切換車輛駕駛模式。

更新檔案：AudiConnect.Web/wwwroot/index.html、cockpit.css、theme.js。基於 Virtual Cockpit 版本；若為更早版本，請使用完整專案。後端、車輛指令、API、OAuth、SQLite 與 cockpit.js 均不修改。
