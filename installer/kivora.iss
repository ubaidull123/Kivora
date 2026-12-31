#define MyAppName "Kivora"
#define MyAppVersion "2.0.2"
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

[UninstallDelete]
Type: files; Name: "{app}\kivora.cmd"

[Code]
var
  WorkspaceDirPage: TInputDirWizardPage;
  KeepWorkspace: Boolean;

function DefaultWorkspaceDir: String;
begin
  { Matches kivora.core.paths.default_root(): %LOCALAPPDATA%\Kivora }
  Result := ExpandConstant('{localappdata}\Kivora');
end;

function PointerFile: String;
begin
  Result := DefaultWorkspaceDir + '\workspace_path.txt';
end;

procedure AddToUserPath(Dir: String);
var
  CurrentPath: String;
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

procedure RemoveFromUserPath(Dir: String);
var
  CurrentPath: String;
  Updated: String;
begin
  if RegQueryStringValue(HKCU, 'Environment', 'Path', CurrentPath) then
  begin
    Updated := ';' + CurrentPath + ';';
    StringChangeEx(Updated, ';' + Dir + ';', ';', True);
    while (Length(Updated) > 0) and (Updated[1] = ';') do
      Updated := Copy(Updated, 2, Length(Updated));
    while (Length(Updated) > 0) and (Updated[Length(Updated)] = ';') do
      Updated := Copy(Updated, 1, Length(Updated) - 1);
    StringChangeEx(Updated, ';;', ';', True);
    RegWriteExpandStringValue(HKCU, 'Environment', 'Path', Updated);
  end;
end;

procedure InitializeWizard;
begin
  WorkspaceDirPage := CreateInputDirPage(
    wpSelectDir,
    'Select Workspace Folder',
    'Where should Kivora store your database, notes, and files?',
    'Kivora keeps everything in one folder. Keep the default, or pick an empty ' +
    'folder (or an existing Kivora workspace) and click Next.',
    False,
    ''
  );
  WorkspaceDirPage.Add('Workspace folder:');
  { Inno validates input directories even on silent installs. Never submit an
    empty path. Existing selections belong to Kivora, including offline drives. }
  WorkspaceDirPage.Values[0] := DefaultWorkspaceDir;
  KeepWorkspace := FileExists(PointerFile);
  if KeepWorkspace then
    Log('Keeping existing workspace pointer without changing its contents.');
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := KeepWorkspace and (PageID = WorkspaceDirPage.ID);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  SelectedWorkspace: String;
begin
  if CurStep = ssPostInstall then
  begin
    AddToUserPath(ExpandConstant('{app}'));
    SaveStringToFile(
      ExpandConstant('{app}\kivora.cmd'),
      '@echo off' + #13#10 + '"' + ExpandConstant('{app}\{#MyAppExeName}') + '" %*' + #13#10,
      False
    );

    { Upgrades must not write the default over the user's workspace.
      The workspace can still be changed in Kivora settings. }
    if KeepWorkspace then
      Exit;
    SelectedWorkspace := Trim(WorkspaceDirPage.Values[0]);
    if SelectedWorkspace <> '' then
    begin
      ForceDirectories(SelectedWorkspace);
      { Remember a non-default workspace so the app finds it on first launch.
        The default needs no pointer: it is the app's own default root. }
      if Lowercase(SelectedWorkspace) <> Lowercase(DefaultWorkspaceDir) then
      begin
        ForceDirectories(DefaultWorkspaceDir);
        SaveStringToFile(PointerFile, SelectedWorkspace, False);
      end
      else if FileExists(PointerFile) then
        DeleteFile(PointerFile);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    { Do not leave a dangling PATH entry behind. Workspace data is never
      deleted: the user's notes and files stay where they are. }
    RemoveFromUserPath(ExpandConstant('{app}'));
    if FileExists(ExpandConstant('{app}\kivora.cmd')) then
      DeleteFile(ExpandConstant('{app}\kivora.cmd'));
  end;
end;
