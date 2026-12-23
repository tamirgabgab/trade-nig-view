# Lane none: what the maps ask of each file (full text)


## frontend/src/store/settingsStore.ts
- [notes :128] ONLY IF OPTION B: the values (:128), the InterfaceLook field (:141), the default (:266) and the sanitiser (:336).

## frontend/src/store/settingsSync.ts
- [notes :92] ONLY IF OPTION B: the field to the document (:92) and back (:214).

## frontend/src/store/settingsSync.test.ts
- [find test :440-450] Only with the settings document: it states the whole tools object. The same for backend/tests/api/test_my_indicator_defaults.py:218, 244, 332 and backend/tests/api/xy8_settings.py:18

## frontend/src/store/appearanceStores.test.ts
- [notes test :38] ONLY IF OPTION B: the sanitiser (:38-43) and the kept look (:87-99) gain the field, and frontend/src/store/settingsSync.test.ts:343 maps it both ways.

## frontend/src/styles/global.css
- [notes :208] ONLY IF OPTION B: the one rule, after Density's.

## frontend/src/components/AppearanceSettings.tsx
- [notes :258] ONLY IF OPTION B: the SettingChoice after Density.

## backend/app/models/settings.py
- [find :789-796] 8, only if decision 3 picks the settings document: tools.recent_commands (max 5), then scripts/gen-api for openapi.json and schema.ts, plus frontend/src/store/indicatorPicksStore.ts:13-39 and 66-98 and frontend/src/store/toolsSettings.ts:19-32 and 43-51. No schema version step: it is a new field with a default
- [notes :186] ONLY IF OPTION B: the field explanations beside correlation and tone (class Appearance, :149).

## backend/tests/api/xy8_settings.py
- [notes test :40] ONLY IF OPTION B: the list of fields added after the settings snapshots gains "explanations", or the "unchanged" tests fail.
