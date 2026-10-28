#define MyAppName "Kivora"
#define MyAppVersion "0.1.2"
#define MyAppPublisher "Kivora"
#define MyAppExeName "Kivora.exe"

[Setup]
AppId={{7E1B2C7A-4E8D-4F1B-9E2A-3C5D6F7A8B90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Kivora
DefaultGroupName=Kivora
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist\installer
OutputBaseFilename=Kivora-Setup-{#MyAppVersion}
SetupIconFile=..\src\kivora\assets\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
CloseApplications=yes
ChangesEnvironment=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Kivora\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Kivora"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Kivora"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,Kivora}"; Flags: nowait postinstall skipifsilent

[Code]
var
  WorkspaceDirPage: TInputDirWizardPage;

procedure InitializeWizard;
begin
  WorkspaceDirPage := CreateInputDirPage(
    wpSelectDir,
    'Select Workspace Folder',
    'Where should Kivora store your local courses, notes, and files?',
    'Select the folder where Kivora will store your workspace data, then click Next.',
    False,
    'KivoraData'
  );
  WorkspaceDirPage.Add('Workspace folder:');
  WorkspaceDirPage.Values[0] := ExpandConstant('{localappdata}\Ubaidullah Saeed\Kivora');
end;

procedure AddToUserPath(Dir: string);
var
  CurrentPath: string;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', CurrentPath) then
    CurrentPath := '';
  if Pos(';' + Lowercase(Dir) + ';', ';' + Lowercase(CurrentPath) + ';') = 0 then
  begin
    if (Length(CurrentPath) > 0) and (CurrentPath[Length(CurrentPath)] <> ';') then
      CurrentPath := CurrentPath + ';';
    CurrentPath := CurrentPath + Dir;
    RegWriteExpandStringValue(HKCU, 'Environment', 'Path', CurrentPath);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  DefaultWorkspace: string;
  SelectedWorkspace: string;
begin
  if CurStep = ssPostInstall then
  begin
    AddToUserPath(ExpandConstant('{app}'));
    SaveStringToFile(
      ExpandConstant('{app}\kivora.cmd'),
      '@echo off' + #13#10 + '"' + ExpandConstant('{app}\{#MyAppExeName}') + '" %*' + #13#10,
      False
    );
    DefaultWorkspace := ExpandConstant('{localappdata}\Ubaidullah Saeed\Kivora');
    SelectedWorkspace := Trim(WorkspaceDirPage.Values[0]);
    if SelectedWorkspace <> '' then
    begin
      ForceDirectories(SelectedWorkspace);
      if (not WizardSilent) and (Lowercase(SelectedWorkspace) <> Lowercase(DefaultWorkspace)) then
      begin
        ForceDirectories(DefaultWorkspace);
        SaveStringToFile(DefaultWorkspace + '\workspace_path.txt', SelectedWorkspace, False);
      end;
    end;
  end;
end;
