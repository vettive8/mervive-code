window.project = {
  name: "Mervive Code", component: "Editor header",
  repo: "https://github.com/vettive8/mervive-code",
  before: "c7fdc30dba6815560f798f08b0e37ea553fcc8a0",
  after: "3895f24a6c7a3e05181cfba767ff692312690244",
  frame: "Windows   /   1920 × 940   /   split view",
  task: "Keep both filenames visible while switching between a lesson and its source.",
  scope: "Matched captures of the first 380 pixels inside the app, using the same sample files. The native Windows caption is unchanged and outside the crop.",
  axes: [
    ["Main menu", "Menu row", "Menu button"],
    ["Document tools", "Full toolbar", "Inline tools"]
  ],
  variants: [
    ["Original", "before.png", 100, "Keep every action in view. The document name appears twice inside the app."],
    ["Menus visible", "v1.png", 70, "Keep File through Go visible. Group reading settings under Aa and file actions under •••."],
    ["Tools visible", "v2.png", 68, "Use ☰ for the main menu. Keep the filename row and individual reading buttons."],
    ["Compact", "v3.png", 38, "Keep one tab row. Open ☰ for menus, Aa for typography and ••• for file actions. Narrow panes move reader actions into •••."]
  ],
  metric: "above document",
  instructions: "In Mervive Code, press Alt+M → View → Header layout → ",
  sources: [
    ["VS Code · layout controls","https://code.visualstudio.com/docs/getstarted/userinterface"],
    ["IntelliJ · toolbar choices","https://www.jetbrains.com/help/idea/new-ui.html"],
    ["Windows · native caption","https://learn.microsoft.com/en-us/windows/apps/design/basics/titlebar-design"]
  ]
};
