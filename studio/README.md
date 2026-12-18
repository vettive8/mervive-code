# Mervive Code Studio

Open index.html locally, or choose **Alt+M → View → Open Design Studio**. Both the captures and the page work offline. GitHub links need a connection.

## Header review

The test keeps two filenames, the outline and source mode accessible in a split workspace. All four versions run in the editor. Choose **Alt+M → View → Header layout**. That selection persists in the local Mervive Code settings. Saving a choice in the browser records review notes only. Export the decision as Markdown to share it.

| Layout | Menu | File actions | Height inside the app |
| --- | --- | --- | --- |
| Original | Row | Separate row | 100 px |
| Menus visible | Row | Inline | 70 px |
| Tools visible | Button | Separate row | 68 px |
| Compact | Button | Inline | 38 px |

The original capture uses c7fdc30. The three alternatives share 3895f24. They differ by settings. The original setting reproduced the old capture pixel for pixel in this Windows check. Measurements exclude the native OS caption. Each capture shows the top 380 px of the same 1920 × 940 client area with fictional lesson content.

## Reuse for another project

Keep each business's reviews in its own repository. Copy index.html and project.js to a new review directory. Keep an immutable folder per component and iteration so older comparisons remain usable. Use a fresh project.js and local images for every review. There is no shared service or cross-project database.

1. Choose one task, one viewport and representative synthetic data. Record the base commit and capture the actual screen.
2. Pick two decisions that can vary independently. Order the variants as original, second decision changed, first decision changed, both changed. Each entry contains name, local capture, height and tradeoff. Use captures at the same scale.
3. Commit the implementation separately. Set the repository URL, two full commit IDs, task, axes, sources and application instructions in project.js. Never put private chat text or credentials in the captures.
4. Check the version links and document the differences. Commit the review folder. Test each combination with unsaved edits, a narrow window, fullscreen and keyboard controls. Run python -B check_header.py in this app for the Windows regression test.
5. For a new implementation, start from the preferred commit in a branch and select the changes to keep. For the four layouts above just choose the setting. No checkout or reset is required.

## Shared desktop patterns

Keep project menus, document identity and contextual controls distinct. Use a single visible filename per editor pane. Retain the operating system caption for dragging and window controls. Group related actions. Offer keyboard access and an overflow menu when space runs out. Use a neutral surface and quiet secondary text. Reserve mint for selected controls and foreground actions in Studio.

KeepPad groups pin and editor buttons in QuietTitleBar. Mervive Browser's GraphiteWindow draws a 30 px caption and handles hit testing. Here the native window frame already handles dragging and snap behavior. Keeping it avoids another implementation of Windows window controls. Mervive Design Lab supplies the pattern of comparing variants with a single task. Party Studio supplies the business-specific scope. The pages in this directory contain no business records.
