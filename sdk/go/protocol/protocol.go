// Package protocol defines the fpv-race-pits plugin protocol v1 (1.2): method names,
// capability and permission identifiers, and the JSON shapes of every
// message. It is the single source of truth shared by the host
// (internal/plugin) and the Go SDK. The normative spec is
// docs/plugins/PROTOCOL.md.
package protocol

import (
	"encoding/json"
	"strconv"
	"strings"
	"time"
)

// Version is the protocol version this package implements ("major.minor").
// Majors are incompatible; minors only add optional fields/methods.
const (
	Version = "1.2"
	Major   = 1
	Minor   = 2
)

// ParseVersion splits "major.minor" (a bare "major" means minor 0).
func ParseVersion(v string) (major, minor int, ok bool) {
	a, b, found := strings.Cut(strings.TrimSpace(v), ".")
	ma, err := strconv.Atoi(a)
	if err != nil || ma < 0 {
		return 0, 0, false
	}
	if !found {
		return ma, 0, true
	}
	mi, err := strconv.Atoi(b)
	if err != nil || mi < 0 {
		return 0, 0, false
	}
	return ma, mi, true
}

// ---- method names ----------------------------------------------------------

// Lifecycle (host → plugin unless noted).
const (
	MethodInitialize      = "initialize"       // request
	MethodInitialized     = "initialized"      // notification
	MethodShutdown        = "shutdown"         // request
	MethodPing            = "ping"             // request, either direction
	MethodEvent           = "event"            // notification: a bus message
	MethodSettingsChanged = "settings.changed" // notification
)

// Plugin → host requests.
const (
	MethodBusPublish        = "bus.publish"
	MethodBusSubscribe      = "bus.subscribe"
	MethodBusUnsubscribe    = "bus.unsubscribe"
	MethodLog               = "log" // notification or request
	MethodSettingsGet       = "settings.get"
	MethodSettingsSet       = "settings.set"
	MethodUIRegisterPanel   = "ui.registerPanel"
	MethodUIUnregisterPanel = "ui.unregisterPanel"
	MethodTimerDetection    = "timer.detection"
	MethodTimerStatus       = "timer.status"
	MethodVideoResult       = "video.result"

	MethodStoreListEvents  = "store.listEvents"
	MethodStoreGetEvent    = "store.getEvent"
	MethodStoreListPilots  = "store.listPilots"
	MethodStoreGetPilot    = "store.getPilot"
	MethodStoreListClubs   = "store.listClubs"
	MethodStoreListStages  = "store.listStages"
	MethodStoreListRounds  = "store.listRounds"
	MethodStoreListRaces   = "store.listRaces"
	MethodStoreGetRace     = "store.getRace"
	MethodStoreListResults = "store.listResults"

	// 1.1: notifications, data feeds and host-mediated HTTP.
	MethodUINotify     = "ui.notify"     // needs the "notifications" permission
	MethodFeedsPublish = "feeds.publish" // a feed declared in contributes.feeds
	MethodNetFetch     = "net.fetch"     // "network" permission + a host in networkHosts

	// 1.2: the plugin's own storage in the app database (kv.*), a fresh REST
	// token, offline-mode and health reports, a sign-in through this
	// computer's browser, and values the app's screens read (ui.setState).
	MethodKVGet        = "kv.get"
	MethodKVPut        = "kv.put"
	MethodKVDelete     = "kv.delete"
	MethodKVList       = "kv.list"
	MethodAPIRefresh   = "api.refresh"
	MethodSyncReport   = "sync.report"   // notification or request
	MethodHealthReport = "health.report" // notification or request
	MethodAuthLoopback = "auth.loopback"
	MethodUISetState   = "ui.setState"
	// MethodDestinationsGet reads which of the plugin's results destinations
	// an event's results go to ("Results go to", chosen per event).
	MethodDestinationsGet = "destinations.get"

	// 1.2 sign-in sites (contributes.signInSites): the app signs the laptop
	// in and keeps the sign-in; the plugin asks for what it needs, only for a
	// site it declared, while it runs.
	MethodSignInGrant        = "signin.grant"        // SignInSiteParams → *SignInGrant (null: signed out)
	MethodSignInToken        = "signin.token"        // SignInTokenParams → SignInToken
	MethodSignInRefreshClubs = "signin.refreshClubs" // SignInSiteParams: ask the site for the clubs again now
	MethodSignInMarkRevoked  = "signin.markRevoked"  // SignInClubParams: a club refused this laptop
	MethodSignInClearRevoked = "signin.clearRevoked" // SignInClubParams: it accepted a request again
	MethodSignInSetPerson    = "signin.setPerson"    // SignInPersonParams: who signed in (the site's whoami)
	MethodSignInSignOut      = "signin.signOut"      // SignInSiteParams

	// 1.2 pronunciation sites (contributes.pronunciationSites): a pilot's
	// name pronunciation as the plugin's site has it, and "tell the sites
	// what waited".
	MethodPronounceFromSite = "pronounce.fromSite" // PronounceFromSiteParams → PronounceFromSiteResult
	MethodPronounceFlush    = "pronounce.flush"    // PronounceFlushParams
)

// Host → plugin capability requests.
const (
	MethodTimerConnect        = "timer.connect"
	MethodTimerDisconnect     = "timer.disconnect"
	MethodTimerSetFrequencies = "timer.setFrequencies"
	MethodTimerStartDetection = "timer.startDetection"
	MethodTimerEndDetection   = "timer.endDetection"

	MethodFormatGenerate  = "format.generate"
	MethodFormatStandings = "format.standings"
	MethodPointsCalculate = "points.calculate"

	MethodTTSVoices     = "tts.voices"
	MethodTTSSynthesize = "tts.synthesize"
	MethodAIModels      = "ai.models"
	MethodAIComplete    = "ai.complete"

	MethodVideoAttach = "video.attach"
	MethodVideoDetach = "video.detach"
	MethodVideoFrame  = "video.frame" // notification

	MethodPlatformStatus = "platform.status"
	MethodPlatformSync   = "platform.sync"

	MethodHardwareList    = "hardware.list"
	MethodHardwareCommand = "hardware.command"

	// 1.1: event data sync providers ("event-sync").
	MethodSyncListEvents   = "sync.listEvents"
	MethodSyncPreview      = "sync.preview"
	MethodSyncApply        = "sync.apply"
	MethodSyncStatus       = "sync.status"
	MethodSyncApplyChanges = "sync.applyChanges"
	MethodSyncPush         = "sync.push"
	MethodSyncUnlink       = "sync.unlink"

	// 1.1: scene sources ("scene-source"): extra template variables for the
	// URL scenes a plugin contributes (optional).
	MethodScenesVariables = "scenes.variables"

	// 1.1: an inbound webhook declared in contributes.webhooks arrived.
	MethodWebhookPrefix = "webhook." // "webhook.<id>"

	// 1.2 (host → plugin).
	MethodNetmodeResume  = "netmode.resume"  // notification: offline mode went off, send what waits
	MethodAuthCallback   = "auth.callback"   // request: the browser came back from a sign-in (AuthCallbackParams)
	MethodMigrateAdopted = "migrate.adopted" // notification: the one-time data handover is done (AdoptedParams)
	// MethodDestinationsChanged (notification, DestinationsResult): the race
	// director changed where an event's results go.
	MethodDestinationsChanged = "destinations.changed"
	// MethodSignInDescribe (request, SignInDescribeParams → SignInDescription):
	// where one of the plugin's sign-in sites is and what to ask for, in a
	// language. Answer within 3 seconds; the host keeps an answer a minute.
	MethodSignInDescribe = "signin.describe"
	// MethodSignInChanged (notification, SignInChanged): the sign-in changed.
	MethodSignInChanged = "signin.changed"
	// 1.2 club history sources (contributes.historySources): a club's past
	// race days on the plugin's site, read when someone looks (30 seconds).
	MethodHistoryClubs   = "history.clubs"   // HistoryClubsParams → []HistoryClub
	MethodHistoryPast    = "history.past"    // HistoryPastParams → HistoryPast
	MethodHistoryResults = "history.results" // HistoryResultsParams → HistoryResults
	// MethodPronouncePush (PronouncePushParams → PronouncePushResult): a
	// pronunciation changed here or on another site; tell the plugin's site.
	MethodPronouncePush = "pronounce.push"
)

// ---- capabilities & permissions --------------------------------------------

// Capabilities a plugin may provide.
const (
	CapTimer          = "timer"
	CapEvents         = "events"
	CapRaceFormat     = "race-format"
	CapPoints         = "points"
	CapVoice          = "voice"
	CapAI             = "ai"
	CapAudio          = "audio"
	CapVideoSource    = "video-source"
	CapVideoProcessor = "video-processor"
	CapUI             = "ui"
	CapPlatform       = "platform"
	CapHardware       = "hardware"
	// 1.1
	CapEventSync   = "event-sync"   // sync.* (list remote events, preview, apply, push back)
	CapSceneSource = "scene-source" // contributes.sceneSources (+ optional scenes.variables)
)

// Capabilities lists every known capability.
var Capabilities = []string{CapTimer, CapEvents, CapRaceFormat, CapPoints, CapVoice, CapAI,
	CapAudio, CapVideoSource, CapVideoProcessor, CapUI, CapPlatform, CapHardware, CapEventSync, CapSceneSource}

// Permissions a plugin may request.
const (
	PermNetwork    = "network"
	PermSerial     = "serial"
	PermFiles      = "files"
	PermVideo      = "video"
	PermAudio      = "audio"
	PermStoreWrite = "store.write"
	// 1.1
	PermStoreRead     = "store.read"    // store.* reads (events, pilots, races, results)
	PermNotifications = "notifications" // ui.notify toasts
	PermSyncWrite     = "sync.write"    // an event-sync provider may create and change events, pilots and rounds
)

// Permissions lists every known permission.
var Permissions = []string{PermNetwork, PermSerial, PermFiles, PermVideo, PermAudio, PermStoreWrite,
	PermStoreRead, PermNotifications, PermSyncWrite}

// ---- topics ----------------------------------------------------------------

// Well-known bus topics produced by the host for plugin-originated data.
const (
	TopicTimerDetection = "timer.detection"
	TopicTimerStatus    = "timer.status"
	TopicVideoResult    = "video.result"
	TopicPluginStatus   = "plugins.status"
)

// PluginTopicPrefix returns "plugin.<id>." — the namespace every plugin may
// publish to without declaring it.
func PluginTopicPrefix(id string) string { return "plugin." + id + "." }

// ValidTopicPattern reports whether p is a valid subscribe/publish pattern:
// "*", an exact topic "a.b", or a prefix wildcard "a.b.*".
func ValidTopicPattern(p string) bool {
	if p == "*" {
		return true
	}
	p = strings.TrimSuffix(p, ".*")
	if p == "" || len(p) > 200 {
		return false
	}
	for _, seg := range strings.Split(p, ".") {
		if seg == "" {
			return false
		}
		for _, r := range seg {
			if !(r == '-' || r == '_' || r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' || r >= '0' && r <= '9') {
				return false
			}
		}
	}
	return true
}

// MatchTopic reports whether topic matches pattern ("*", exact, or "a.*"
// which matches any topic strictly under "a.").
func MatchTopic(pattern, topic string) bool {
	if pattern == "*" {
		return true
	}
	if prefix, ok := strings.CutSuffix(pattern, "*"); ok {
		return strings.HasPrefix(topic, prefix) && len(topic) > len(prefix)
	}
	return pattern == topic
}

// MatchAny reports whether topic matches any pattern.
func MatchAny(patterns []string, topic string) bool {
	for _, p := range patterns {
		if MatchTopic(p, topic) {
			return true
		}
	}
	return false
}

// ---- lifecycle -------------------------------------------------------------

// HostInfo identifies the host application.
type HostInfo struct {
	Name    string `json:"name"`    // "fpv-race-pits"
	Version string `json:"version"` // semver
	OS      string `json:"os"`      // GOOS values: windows, darwin, linux
	Arch    string `json:"arch"`    // GOARCH values: amd64, arm64
	// APIURL is the host's local HTTP base URL (e.g. "http://127.0.0.1:8055"),
	// if the plugin wants to use the public REST/SSE API directly.
	APIURL string `json:"apiUrl,omitempty"`

	// 1.2
	// API is the plugin's own REST access (manifest apiScopes): a token
	// minted for this run, valid from this computer only and revoked when the
	// plugin stops. Absent when the plugin asks for no apiScopes (or the
	// host's listener isn't up). api.refresh hands out a new one.
	API *APIAccess `json:"api,omitempty"`
	// Demo: the app runs with demo data (a plugin may start its own stand-in
	// for the service it talks to).
	Demo bool `json:"demo,omitempty"`
	// Offline: offline mode is on — don't try the internet; keep what you
	// would send until netmode.resume.
	Offline bool `json:"offline,omitempty"`
	// ClubLanguage is the club's language (BCP-47), for text the plugin
	// writes when no reader is known (logs, health, notifications).
	ClubLanguage string `json:"clubLanguage,omitempty"`
}

// APIAccess is initialize.host.api and the reply to api.refresh.
type APIAccess struct {
	// URL is the REST base, e.g. "http://127.0.0.1:8055/api/v1".
	URL string `json:"url"`
	// Token goes in "Authorization: Bearer <token>".
	Token  string   `json:"token"`
	Scopes []string `json:"scopes"`
}

// PluginInstance tells a plugin about itself.
type PluginInstance struct {
	ID      string `json:"id"`
	Version string `json:"version"`
	Dir     string `json:"dir,omitempty"`     // install folder (read-only by convention)
	DataDir string `json:"dataDir,omitempty"` // private writable folder
}

// InitializeParams is sent by the host as the first request.
type InitializeParams struct {
	ProtocolVersion string          `json:"protocolVersion"`
	Host            HostInfo        `json:"host"`
	Plugin          PluginInstance  `json:"plugin"`
	Transport       string          `json:"transport"`   // "stdio" | "websocket"
	Permissions     []string        `json:"permissions"` // granted
	Settings        json.RawMessage `json:"settings"`    // current values (defaults applied)
	Locale          string          `json:"locale,omitempty"`
}

// InitializeResult is the plugin's reply.
type InitializeResult struct {
	ProtocolVersion string `json:"protocolVersion"`
	// Capabilities maps each provided capability to its details object
	// (e.g. TimerInfo for "timer"). Must be a subset of the manifest's.
	Capabilities map[string]json.RawMessage `json:"capabilities"`
	// Subscribe adds topic patterns to the manifest's subscribe list.
	Subscribe []string `json:"subscribe,omitempty"`
}

// Event is the params of the "event" notification: one bus message.
type Event struct {
	Seq   uint64          `json:"seq"`
	Time  time.Time       `json:"time"`
	Topic string          `json:"topic"`
	Data  json.RawMessage `json:"data,omitempty"`
}

// Caller is "_caller" (1.2): who asked, added to the params of action.<name>,
// sync.* and auth.callback, so a plugin answers in the reader's language and
// knows the address the browser reached this app on.
type Caller struct {
	Lang   string `json:"lang,omitempty"`   // the reader's language (BCP-47)
	Role   string `json:"role,omitempty"`   // admin | director | marshal | announcer | viewer | pilot | agent
	Origin string `json:"origin,omitempty"` // the browser's origin, e.g. "http://127.0.0.1:8055"
	Port   int    `json:"port,omitempty"`   // the port the browser reached this app on (for auth.loopback)
}

// CallerKey is the params key the host adds Caller under.
const CallerKey = "_caller"

// ShutdownParams is sent with "shutdown".
type ShutdownParams struct {
	Reason string `json:"reason,omitempty"` // "disable" | "restart" | "exit" | "update"
}

// ---- core plugin → host ----------------------------------------------------

// PublishParams is bus.publish.
type PublishParams struct {
	Topic string          `json:"topic"`
	Data  json.RawMessage `json:"data,omitempty"`
}

// PublishResult is the bus sequence number assigned.
type PublishResult struct {
	Seq uint64 `json:"seq"`
}

// SubscribeParams is bus.subscribe / bus.unsubscribe.
type SubscribeParams struct {
	Topics []string `json:"topics"`
}

// SubscribeResult returns the full active pattern list.
type SubscribeResult struct {
	Topics []string `json:"topics"`
}

// Log levels.
const (
	LevelDebug = "debug"
	LevelInfo  = "info"
	LevelWarn  = "warn"
	LevelError = "error"
)

// LogParams is "log".
type LogParams struct {
	Level   string         `json:"level"`
	Message string         `json:"message"`
	Fields  map[string]any `json:"fields,omitempty"`
}

// SettingsSetParams is settings.set: Values are merged (top-level keys) into
// the stored settings, then validated against the manifest schema.
type SettingsSetParams struct {
	Values json.RawMessage `json:"values"`
}

// IDParams is used by store.get* and store.list* scoped to an event.
type IDParams struct {
	ID string `json:"id"`
}

// Panel describes a UI panel.
type Panel struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	// Exactly one of URL (served by the plugin, e.g. http://127.0.0.1:port/)
	// or Path (relative to the manifest's ui.static folder).
	URL  string `json:"url,omitempty"`
	Path string `json:"path,omitempty"`
	// Placement: "operator" (fluid page), "stage" (scaled 1920x1080 canvas),
	// "overlay" (transparent OBS overlay), "setup" (settings tab), "widget"
	// (dashboard tile).
	Placement string `json:"placement,omitempty"`
	Width     int    `json:"width,omitempty"`  // design size in canvas px (stage/overlay/widget)
	Height    int    `json:"height,omitempty"` //
	Icon      string `json:"icon,omitempty"`
}

// ---- timer -----------------------------------------------------------------

// TimerInfo is the "timer" capability details.
type TimerInfo struct {
	// Name shown in the timer list, e.g. "LapRF 8-way".
	Name string `json:"name,omitempty"`
	// MaxChannels the hardware can time at once (0 = unlimited).
	MaxChannels int `json:"maxChannels,omitempty"`
	// Features: "rssi", "frequencies" (host may set frequencies),
	// "raceControl" (timer can start/stop races itself), "voltage",
	// "split" (can act as a sector gate), "manual".
	Features []string `json:"features,omitempty"`
}

// TimerConnectParams is timer.connect.
type TimerConnectParams struct {
	// Role: "primary" | "split" | "raceControl".
	Role string `json:"role"`
	// TimerIndex: 0 primary, 1..N split gates.
	TimerIndex int `json:"timerIndex"`
}

// Frequency is one timed seat.
type Frequency struct {
	Seat         int    `json:"seat"` // 0-based node/receiver index
	FrequencyMHz int    `json:"frequencyMHz"`
	ChannelID    string `json:"channelId,omitempty"`
	Band         string `json:"band,omitempty"`
	Channel      int    `json:"channel,omitempty"`
	PilotID      string `json:"pilotId,omitempty"`
	Sensitivity  int    `json:"sensitivity,omitempty"` // pilot sensitivity %, 0 = default
}

// SetFrequenciesParams is timer.setFrequencies.
type SetFrequenciesParams struct {
	Frequencies []Frequency `json:"frequencies"`
}

// StartDetectionParams is timer.startDetection.
type StartDetectionParams struct {
	RaceID string    `json:"raceId,omitempty"`
	Start  time.Time `json:"start"` // race start wall time (host clock)
	// Staggered: hardware should not expect a common start.
	Staggered bool `json:"staggered,omitempty"`
	// MinLapMs is the event min lap time; timers may use it to debounce.
	MinLapMs int64 `json:"minLapMs,omitempty"`
}

// Detection is timer.detection (plugin → host).
type Detection struct {
	Seat         int    `json:"seat"`
	FrequencyMHz int    `json:"frequencyMHz,omitempty"`
	PilotID      string `json:"pilotId,omitempty"` // if the timer knows (e.g. transponder)
	// Time is the wall-clock time of the pass. Zero = host receive time.
	Time time.Time `json:"time,omitempty"`
	// TimerTimeMs is the timer's own clock, if it has one (for drift
	// correction / marshalling).
	TimerTimeMs *int64 `json:"timerTimeMs,omitempty"`
	Peak        int    `json:"peak,omitempty"` // RSSI peak
	// TimerIndex overrides the connected index (0 primary, 1..N split).
	TimerIndex *int `json:"timerIndex,omitempty"`
}

// TimerStatus is timer.status (plugin → host).
type TimerStatus struct {
	Connected bool   `json:"connected"`
	State     string `json:"state,omitempty"` // "idle" | "detecting" | "error" | ...
	Message   string `json:"message,omitempty"`
	// RSSI current values per seat.
	RSSI    []SeatValue `json:"rssi,omitempty"`
	Voltage float64     `json:"voltage,omitempty"`
}

// SeatValue is a per-seat reading.
type SeatValue struct {
	Seat  int     `json:"seat"`
	Value float64 `json:"value"`
}

// ---- race-format (mirrors the classic Lua generate() format scripts) -------------------

// FormatRound is the "round" argument of generate(). Field names match the
// classic Lua table keys so existing format scripts port 1:1.
type FormatRound struct {
	Number       int    `json:"number"`
	Name         string `json:"name"`
	EventType    string `json:"event_type"`
	GameTypeName string `json:"game_type_name"`
	StageIndex   int    `json:"stage_index"`
	// Extra ids (not in the classic tables): useful for store.* lookups.
	ID      string `json:"id,omitempty"`
	EventID string `json:"event_id,omitempty"`
	StageID string `json:"stage_id,omitempty"`
}

// FormatPilot is an entry of "pilots".
type FormatPilot struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

// FormatChannel is an entry of "channels".
type FormatChannel struct {
	ID             string `json:"id"`
	Name           string `json:"name"`
	Band           string `json:"band"`
	BandType       string `json:"band_type"`
	ChannelGroupID *int   `json:"channel_group_id"`
	FrequencyMHz   int    `json:"frequency_mhz,omitempty"` // not in the classic tables
}

// FormatOptions is "options".
type FormatOptions struct {
	MaxPilotsPerRace int `json:"max_pilots_per_race"`
	TargetLaps       int `json:"target_laps"`
	PBLaps           int `json:"pb_laps"`
	// Stage holds the stage's free-form options (not in the classic tables).
	Stage map[string]any `json:"stage,omitempty"`
}

// GenerateParams is format.generate: generate(round, pilots, channels, options).
type GenerateParams struct {
	Format   string          `json:"format,omitempty"` // format id when a plugin offers several
	Round    FormatRound     `json:"round"`
	Pilots   []FormatPilot   `json:"pilots"`
	Channels []FormatChannel `json:"channels"`
	Options  FormatOptions   `json:"options"`
}

// FormatRace is one race in a generate() result. The host assigns channels
// (preserving previous channels where possible) exactly like classic format scripts, unless
// Channels is given.
type FormatRace struct {
	Pilots     []string `json:"pilots"`
	Channels   []string `json:"channels,omitempty"` // optional, same index as Pilots
	Bracket    string   `json:"bracket,omitempty"`
	TargetLaps int      `json:"target_laps,omitempty"`
}

// GenerateResult is the reply to format.generate. Round (optional) may change
// name / event_type / game_type_name, like the classic ApplyRoundTable.
type GenerateResult struct {
	Round *FormatRound `json:"round,omitempty"`
	Races []FormatRace `json:"races"`
}

// FormatInfo is the "race-format" capability details.
type FormatInfo struct {
	Formats []FormatDescriptor `json:"formats"`
}

// FormatDescriptor names one format a plugin offers.
type FormatDescriptor struct {
	ID           string `json:"id"`
	Name         string `json:"name"`
	Description  string `json:"description,omitempty"`
	HasStandings bool   `json:"hasStandings,omitempty"`
}

// StandingsParams is format.standings.
type StandingsParams struct {
	Format  string        `json:"format,omitempty"`
	Pilots  []FormatPilot `json:"pilots"`
	Options FormatOptions `json:"options"`
}

// StandingsResult mirrors the classic standings() table.
type StandingsResult struct {
	Headings []string       `json:"headings"`
	Rows     []StandingsRow `json:"rows"`
}

// StandingsRow is one standings line.
type StandingsRow struct {
	Name    string   `json:"name"`
	PilotID string   `json:"pilot_id,omitempty"`
	Values  []string `json:"values"`
}

// ---- points ----------------------------------------------------------------

// PointsParams is points.calculate for one race.
type PointsParams struct {
	EventID string          `json:"eventId"`
	RaceID  string          `json:"raceId"`
	Results []PointsRaceRow `json:"results"`
}

// PointsRaceRow is a pilot's race outcome before points.
type PointsRaceRow struct {
	PilotID      string `json:"pilotId"`
	Position     int    `json:"position"`
	LapsFinished int    `json:"lapsFinished"`
	TimeMs       int64  `json:"timeMs"`
	BestLapMs    int64  `json:"bestLapMs,omitempty"`
	DNF          bool   `json:"dnf"`
}

// PointsResult assigns points.
type PointsResult struct {
	Points []PilotPoints `json:"points"`
}

// PilotPoints is one pilot's points.
type PilotPoints struct {
	PilotID string `json:"pilotId"`
	Points  int    `json:"points"`
}

// ---- voice -----------------------------------------------------------------

// Voice describes a TTS voice.
type Voice struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	Language string `json:"language,omitempty"` // BCP-47
	Gender   string `json:"gender,omitempty"`
}

// VoicesResult is tts.voices.
type VoicesResult struct {
	Voices []Voice `json:"voices"`
}

// SynthesizeParams is tts.synthesize.
type SynthesizeParams struct {
	Text       string  `json:"text"`
	Voice      string  `json:"voice,omitempty"`
	SSML       bool    `json:"ssml,omitempty"`
	Rate       float64 `json:"rate,omitempty"`   // 1.0 = normal
	Format     string  `json:"format,omitempty"` // "wav" (default) | "pcm_s16le"
	SampleRate int     `json:"sampleRate,omitempty"`
	// ReturnPath asks the plugin to write the audio to a file and return its
	// path instead of inline base64 (for long audio).
	ReturnPath bool `json:"returnPath,omitempty"`
}

// SynthesizeResult carries audio inline (Audio, base64 in JSON) or by Path.
type SynthesizeResult struct {
	Format     string `json:"format"`
	SampleRate int    `json:"sampleRate"`
	Channels   int    `json:"channels"`
	Audio      []byte `json:"audio,omitempty"`
	Path       string `json:"path,omitempty"`
	DurationMs int64  `json:"durationMs,omitempty"`
}

// ---- ai --------------------------------------------------------------------

// AIMessage is one chat message.
type AIMessage struct {
	Role    string `json:"role"` // "user" | "assistant"
	Content string `json:"content"`
}

// AICompleteParams is ai.complete.
type AICompleteParams struct {
	Model       string      `json:"model,omitempty"`
	System      string      `json:"system,omitempty"`
	Messages    []AIMessage `json:"messages"`
	MaxTokens   int         `json:"maxTokens,omitempty"`
	Temperature *float64    `json:"temperature,omitempty"`
	// JSON asks for a JSON-object answer.
	JSON bool `json:"json,omitempty"`
}

// AICompleteResult is the answer.
type AICompleteResult struct {
	Text  string  `json:"text"`
	Model string  `json:"model,omitempty"`
	Usage AIUsage `json:"usage,omitempty"`
}

// AIUsage counts tokens.
type AIUsage struct {
	InputTokens  int `json:"inputTokens,omitempty"`
	OutputTokens int `json:"outputTokens,omitempty"`
}

// ---- video-processor -------------------------------------------------------

// VideoAttachParams is video.attach: start processing a stream. The frames
// live in a shared-memory ring at Path (see sdk/go/framering and PROTOCOL.md).
type VideoAttachParams struct {
	StreamID string  `json:"streamId"`
	Path     string  `json:"path"`
	Width    int     `json:"width"`
	Height   int     `json:"height"`
	PixFmt   string  `json:"pixfmt"`
	FPS      float64 `json:"fps"`
	Slots    int     `json:"slots"`
}

// VideoFrame is the video.frame notification: a new frame is ready.
type VideoFrame struct {
	StreamID string `json:"streamId"`
	Seq      uint64 `json:"seq"`
	Slot     int    `json:"slot"`
}

// VideoResult is video.result (plugin → host).
type VideoResult struct {
	StreamID   string           `json:"streamId"`
	Seq        uint64           `json:"seq"`
	Detections []VideoDetection `json:"detections"`
}

// VideoDetection is one detected object. Box is normalised 0..1.
type VideoDetection struct {
	Label   string         `json:"label"`
	Score   float64        `json:"score"`
	Box     Box            `json:"box"`
	TrackID string         `json:"trackId,omitempty"`
	Attrs   map[string]any `json:"attrs,omitempty"`
}

// Box is a normalised rectangle.
type Box struct {
	X float64 `json:"x"`
	Y float64 `json:"y"`
	W float64 `json:"w"`
	H float64 `json:"h"`
}

// VideoProcessorInfo is the "video-processor" capability details.
type VideoProcessorInfo struct {
	PixFmts []string `json:"pixfmts"`          // accepted formats, preferred first
	Width   int      `json:"width,omitempty"`  // preferred size (0 = any)
	Height  int      `json:"height,omitempty"` //
	MaxFPS  float64  `json:"maxFps,omitempty"`
	Labels  []string `json:"labels,omitempty"`
}

// ---- 1.1: notifications, feeds, net.fetch ----------------------------------

// NotifyParams is ui.notify: a toast in the fpv-race-pits app.
type NotifyParams struct {
	Level   string `json:"level,omitempty"` // info (default) | success | warning | error
	Title   string `json:"title,omitempty"`
	Message string `json:"message"`
	// Link is an in-app path (e.g. "/settings/plugins/<id>") to open.
	Link string `json:"link,omitempty"`
}

// FeedPublishParams is feeds.publish: the latest value of a data feed that
// custom views can bind a widget to.
type FeedPublishParams struct {
	Feed string          `json:"feed"`
	Data json.RawMessage `json:"data"`
}

// FetchParams is net.fetch: the host makes the HTTP request (only to hosts
// the manifest lists in networkHosts; never to private addresses unless the
// host is listed literally).
type FetchParams struct {
	Method  string            `json:"method,omitempty"` // GET default
	URL     string            `json:"url"`
	Headers map[string]string `json:"headers,omitempty"`
	Body    string            `json:"body,omitempty"` // text body
	// BodyBase64 is a binary body (instead of Body).
	BodyBase64 string `json:"bodyBase64,omitempty"`
	TimeoutMs  int    `json:"timeoutMs,omitempty"`
}

// FetchResult is the reply to net.fetch (bodies over 4 MB are cut).
type FetchResult struct {
	Status  int               `json:"status"`
	Headers map[string]string `json:"headers"`
	Body    string            `json:"body"`
	// BodyBase64 is set instead of Body when the reply is not text.
	BodyBase64 string `json:"bodyBase64,omitempty"`
}

// ---- 1.1: event sync -------------------------------------------------------

// SyncListParams is sync.listEvents.
type SyncListParams struct {
	Search string `json:"search,omitempty"`
	From   string `json:"from,omitempty"`   // YYYY-MM-DD
	To     string `json:"to,omitempty"`     // YYYY-MM-DD
	Status string `json:"status,omitempty"` // upcoming | past | linked | all
	// Caller (1.2) is who asked.
	Caller *Caller `json:"_caller,omitempty"`
}

// SyncRemoteEvent is one event the remote system offers.
type SyncRemoteEvent struct {
	RemoteID string `json:"remoteId"`
	Name     string `json:"name"`
	Date     string `json:"date,omitempty"`
	EndDate  string `json:"endDate,omitempty"`
	Club     string `json:"club,omitempty"`
	Venue    string `json:"venue,omitempty"`
	Status   string `json:"status,omitempty"` // upcoming | today | past
	Pilots   int    `json:"pilots"`
	Rounds   int    `json:"rounds"`
	Current  bool   `json:"current,omitempty"`
	// EventID is the local event it is linked with (null = none).
	EventID   *string `json:"eventId"`
	EventName string  `json:"eventName,omitempty"`
}

// SyncListResult is the reply to sync.listEvents.
type SyncListResult struct {
	Events    []SyncRemoteEvent `json:"events"`
	Suggested string            `json:"suggested,omitempty"`
}

// SyncTarget names a remote event and (optionally) the local event to sync into.
type SyncTarget struct {
	RemoteID string `json:"remoteId"`
	EventID  string `json:"eventId,omitempty"`
	// Caller (1.2) is who asked.
	Caller *Caller `json:"_caller,omitempty"`
}

// SyncEventParams names a local event.
type SyncEventParams struct {
	EventID string `json:"eventId"`
	// Version is the change set the director reviewed (sync.applyChanges).
	Version int `json:"version,omitempty"`
	// Destinations (1.2, sync.push) are the ids of the plugin's results
	// destinations this event's results go to (contributes.destinations, as
	// chosen in "Results go to"): send to these only — [] means nowhere. null
	// for a plugin that declares no destinations (and in other sync.* calls).
	Destinations []string `json:"destinations"`
	// Caller (1.2) is who asked.
	Caller *Caller `json:"_caller,omitempty"`
}

// SyncPreviewPilot is a remote entrant and how it maps to a pilot here.
type SyncPreviewPilot struct {
	Name         string `json:"name"`
	Class        string `json:"class,omitempty"`
	Match        string `json:"match"` // linked | callsign | close | ambiguous | new
	PilotName    string `json:"pilotName,omitempty"`
	Video        string `json:"video,omitempty"` // Analog | HDZero | DJI | Walksnail …
	Band         string `json:"band,omitempty"`
	Channel      string `json:"channel,omitempty"`
	FrequencyMHz int    `json:"frequencyMHz,omitempty"`
	Scratched    bool   `json:"scratched,omitempty"`
}

// SyncPreviewClass is a class the sync creates or links.
type SyncPreviewClass struct {
	Name   string `json:"name"`
	Action string `json:"action"` // create | link
}

// SyncPreviewSeat is a pilot's seat in a pre-seeded heat.
type SyncPreviewSeat struct {
	Pilot        string `json:"pilot"`
	Channel      string `json:"channel,omitempty"`
	FrequencyMHz int    `json:"frequencyMHz,omitempty"`
}

// SyncPreviewHeat is a heat (race) the sync creates.
type SyncPreviewHeat struct {
	Name  string            `json:"name"`
	Seats []SyncPreviewSeat `json:"seats"`
}

// SyncPreviewRound is a block of the round plan.
type SyncPreviewRound struct {
	Name    string            `json:"name"`
	Stage   string            `json:"stage"` // practice | time_trial | qualifying | final
	Class   string            `json:"class,omitempty"`
	Format  string            `json:"format"` // plain words
	Creates int               `json:"creates"`
	Heats   []SyncPreviewHeat `json:"heats"`
	// HeatsNote says where heats come from when none are pre-seeded.
	HeatsNote string `json:"heatsNote,omitempty"`
}

// SyncChange is one change, described.
type SyncChange struct {
	Op          string `json:"op"`
	Description string `json:"description"`
	Skipped     bool   `json:"skipped,omitempty"`
	Reason      string `json:"reason,omitempty"`
}

// SyncPreview is the reply to sync.preview: what an apply would do.
type SyncPreview struct {
	RemoteID  string             `json:"remoteId"`
	Name      string             `json:"name"`
	Date      string             `json:"date,omitempty"`
	Version   int                `json:"version"`
	EventID   *string            `json:"eventId"`
	EventName string             `json:"eventName"`
	Linked    bool               `json:"linked"`
	Counts    map[string]int     `json:"counts"`
	Classes   []SyncPreviewClass `json:"classes"`
	Pilots    []SyncPreviewPilot `json:"pilots"`
	Rounds    []SyncPreviewRound `json:"rounds"`
	Changes   []SyncChange       `json:"changes"`
	Warnings  []string           `json:"warnings"`
}

// SyncState is the reply to sync.apply, sync.status and sync.applyChanges.
type SyncState struct {
	EventID    string     `json:"eventId"`
	RemoteID   string     `json:"remoteId"`
	RemoteName string     `json:"remoteName"`
	Version    int        `json:"version"`
	LinkedAt   *time.Time `json:"linkedAt,omitempty"`
	AppliedAt  *time.Time `json:"appliedAt,omitempty"`
	CheckedAt  *time.Time `json:"checkedAt,omitempty"`
	// Incoming are changes made on the remote side, waiting for review
	// ("N changes from AUFPV").
	Incoming        []SyncChange `json:"incoming"`
	IncomingVersion int          `json:"incomingVersion,omitempty"`
	// Outgoing are changes made here, waiting to be sent.
	Outgoing  []SyncChange `json:"outgoing"`
	Conflict  string       `json:"conflict,omitempty"`
	LastError string       `json:"lastError,omitempty"`
	Summary   string       `json:"summary"`
}

// ---- 1.2: storage, REST, offline mode, health, platforms, sign-in ------------

// Action limits on POST /api/v1/plugins/{id}/actions/{name} (a button, a
// page's bridge `action`). A hidden action — one the plugin's own pages call
// like an RPC (actions[].hidden) — may carry a file and take longer.
const (
	ActionMaxBody       = 1 << 20
	ActionTimeout       = 30 * time.Second
	HiddenActionMaxBody = 32 << 20
	HiddenActionTimeout = 5 * time.Minute
)

// KV limits.
const (
	// KVQuota is how much a plugin may keep in kv.* (all collections).
	KVQuota = 64 << 20
	// KVMaxDoc is the largest single document.
	KVMaxDoc = 8 << 20
)

// KVKey names one document: kv.get and kv.delete. EventID scopes it to an
// event: the document is deleted with the event.
type KVKey struct {
	Collection string `json:"collection"`
	ID         string `json:"id"`
	EventID    string `json:"eventId,omitempty"`
	// Version (kv.delete): only delete if it is still this version.
	Version *int64 `json:"version,omitempty"`
}

// KVDoc is a stored document (kv.get; kv.list items).
type KVDoc struct {
	Collection string          `json:"collection"`
	ID         string          `json:"id"`
	EventID    string          `json:"eventId,omitempty"`
	Version    int64           `json:"version"`
	UpdatedAt  time.Time       `json:"updatedAt"`
	Data       json.RawMessage `json:"data"`
}

// KVPutParams is kv.put. Version is optimistic concurrency: 0 = the
// document must not exist yet, n = it must still be version n, absent = any.
type KVPutParams struct {
	Collection string          `json:"collection"`
	ID         string          `json:"id"`
	EventID    string          `json:"eventId,omitempty"`
	Version    *int64          `json:"version,omitempty"`
	Data       json.RawMessage `json:"data"`
}

// KVPutResult is the new version.
type KVPutResult struct {
	Version int64 `json:"version"`
}

// KVListParams is kv.list: a collection's documents, optionally only one
// event's, in id order; After continues from the last id of a page.
type KVListParams struct {
	Collection string `json:"collection"`
	EventID    string `json:"eventId,omitempty"`
	After      string `json:"after,omitempty"`
	Limit      int    `json:"limit,omitempty"` // default and max 500
}

// KVListResult is a page of documents; Next is set when there are more.
type KVListResult struct {
	Docs []KVDoc `json:"docs"`
	Next string  `json:"next,omitempty"`
}

// SyncReport is sync.report: the plugin's sync, as the header, offline mode
// and Settings show it (like the club website's).
type SyncReport struct {
	// Name shown to the race director (default: the plugin's name).
	Name string `json:"name,omitempty"`
	// Connected: set up (signed in, linked).
	Connected bool `json:"connected"`
	// Waiting: changes kept on this computer that haven't been sent yet.
	Waiting    int        `json:"waiting"`
	LastSyncAt *time.Time `json:"lastSyncAt,omitempty"`
	// State: synced | sending | waiting | problem | not-connected.
	State   string `json:"state"`
	Summary string `json:"summary,omitempty"`
	// Destinations are the plugin's results destinations as they are now
	// (connected, and the label that names them, e.g. "AUFPV · FPV Rebels").
	// A declared destination it doesn't list is connected when the sync is.
	Destinations []DestinationState `json:"destinations,omitempty"`
}

// DestinationState is a results destination's state in sync.report.
type DestinationState struct {
	ID        string `json:"id"`
	Label     string `json:"label,omitempty"`
	Connected bool   `json:"connected"`
}

// DestinationsParams is destinations.get.
type DestinationsParams struct {
	EventID string `json:"eventId"`
}

// DestinationChoice is one of the plugin's destinations and whether the
// event's results go there (default: every connected one).
type DestinationChoice struct {
	ID        string `json:"id"`
	Label     string `json:"label"`
	Connected bool   `json:"connected"`
	Chosen    bool   `json:"chosen"`
}

// DestinationsResult answers destinations.get (and is destinations.changed).
type DestinationsResult struct {
	EventID      string              `json:"eventId"`
	Destinations []DestinationChoice `json:"destinations"`
}

// Health states.
const (
	HealthOK    = "ok"
	HealthWarn  = "warn"
	HealthError = "error"
	HealthOff   = "off"
)

// HealthItem is one line of the plugin's health.
type HealthItem struct {
	Key    string `json:"key"`
	Name   string `json:"name"`
	State  string `json:"state"` // ok | warn | error | off
	Detail string `json:"detail,omitempty"`
	// Href is an app path to fix it, e.g. "/settings/plugins/<id>".
	Href string `json:"href,omitempty"`
}

// HealthReport is health.report: replaces the plugin's health; kept for 2
// minutes (report again to keep it).
type HealthReport struct {
	Items []HealthItem `json:"items"`
}

// PlatformStatus is a platform's sync state (Platform.status).
type PlatformStatus struct {
	State       string     `json:"state"` // linked | syncing | offline | error | unlinked
	Summary     string     `json:"summary,omitempty"`
	QueueLength int        `json:"queueLength"`
	Failed      int        `json:"failed"`
	LastSyncAt  *time.Time `json:"lastSyncAt,omitempty"`
}

// Platform is the reply to platform.status ("platform" capability): a place
// this laptop publishes results to, listed by GET /platforms.
type Platform struct {
	ID     string         `json:"id"`
	Name   string         `json:"name"`
	Kind   string         `json:"kind"` // "plugin" (the host sets it)
	Linked bool           `json:"linked"`
	Status PlatformStatus `json:"status"`
	// PageURL is the app path of its settings page.
	PageURL string `json:"pageUrl,omitempty"`
}

// AuthLoopbackParams is auth.loopback: start a sign-in whose browser
// redirect comes back to this app (http://127.0.0.1:<port>/auth/callback).
type AuthLoopbackParams struct {
	// Label says what is signing in, for the page the browser lands on.
	Label string `json:"label,omitempty"`
	// Port the browser reaches this app on (the action's _caller.port);
	// default the app's own. Must be 1024 or more.
	Port int `json:"port,omitempty"`
}

// AuthLoopbackResult is where to send the browser back to, and the state to
// put in the sign-in request.
type AuthLoopbackResult struct {
	CallbackURL string    `json:"callbackUrl"`
	State       string    `json:"state"`
	ExpiresAt   time.Time `json:"expiresAt"`
}

// AuthCallbackParams is auth.callback: the browser came back with Code for
// State (Query holds every other query parameter).
type AuthCallbackParams struct {
	State  string            `json:"state"`
	Code   string            `json:"code,omitempty"`
	Query  map[string]string `json:"query,omitempty"`
	Caller *Caller           `json:"_caller,omitempty"`
}

// AuthCallbackResult is what the callback page shows: OK and a Message, and
// To, an app path to offer next.
type AuthCallbackResult struct {
	OK      bool   `json:"ok"`
	Message string `json:"message,omitempty"`
	To      string `json:"to,omitempty"`
}

// AdoptedParams is migrate.adopted: the host copied the legacy data the
// manifest's "adopt" names into the plugin's KV once. Collections counts the
// documents per KV collection; Settings lists the KV documents made from
// settings.
type AdoptedParams struct {
	Collections map[string]int `json:"collections"`
	Settings    []string       `json:"settings,omitempty"`
}

// UIState is ui.setState's params (and result): values the app's screens
// read in slot and command "when" conditions, e.g. {"linked": true}. Merged
// into the current state by key; a null value removes a key. At most 4 KB in
// all. The host forgets it when the plugin stops.
type UIState map[string]json.RawMessage

// ---- 1.2: sign-in sites ------------------------------------------------------

// Sign-in sites (contributes.signInSites): a plugin adds "Sign in with …" to
// the app's sign-in screen. The app runs the sign-in with its own OAuth client
// and keeps it (the grant); the plugin says where the site is
// (signin.describe), hears when the sign-in changes (signin.changed) and asks
// for a club's access token when it calls that club (signin.token). The
// refresh token never leaves the app: the sites rotate it on every use, so a
// copy would only get the sign-in revoked.

// SignInSiteParams names one of the plugin's sign-in sites.
type SignInSiteParams struct {
	Site string `json:"site"`
}

// SignInDescribeParams is signin.describe.
type SignInDescribeParams struct {
	Site string `json:"site"`
	// Lang is the reader's language (BCP-47) for About.
	Lang string `json:"lang,omitempty"`
}

// SignInDescription answers signin.describe.
type SignInDescription struct {
	// Base is where the site's sign-in metadata is
	// (<base>/.well-known/oauth-authorization-server): https, or http on
	// this computer only.
	Base string `json:"base"`
	// Scope asked for ("" = the app's default: timing:publish timing:events
	// offline_access).
	Scope string `json:"scope,omitempty"`
	// About is what the sign-in screen says about the site in Lang.
	About *SignInAbout `json:"about,omitempty"`
	// OtherWays is the app page with the site's other ways to connect (a
	// club key); read once each time the plugin starts. Default: the
	// plugin's settings page.
	OtherWays string `json:"otherWays,omitempty"`
	// CreateClub is the site's own page for making a new club (opened in the
	// browser).
	CreateClub string `json:"createClub,omitempty"`
}

// SignInAbout is one line under the site's button and, behind "How … works",
// a few short points.
type SignInAbout struct {
	Intro  string             `json:"intro,omitempty"`
	Title  string             `json:"title,omitempty"`
	Points []SignInAboutPoint `json:"points,omitempty"`
}

// SignInAboutPoint is one short heading and its plain-words text.
type SignInAboutPoint struct {
	Title string `json:"title"`
	Text  string `json:"text"`
}

// signin.changed kinds.
const (
	SignInSignedIn  = "signedIn"  // a sign-in finished (Grant is it)
	SignInSignedOut = "signedOut" // the person signed out (no Grant)
	SignInChange    = "changed"   // the clubs, a refusal or "sign in again" changed (Grant is null when signed out)
)

// SignInChanged is signin.changed.
type SignInChanged struct {
	Site  string       `json:"site"`
	Kind  string       `json:"kind"`
	Grant *SignInGrant `json:"grant,omitempty"`
}

// SignInGrant is a site's sign-in on this laptop as signin.grant and
// signin.changed give it: who, which clubs, which refused. It is the app's
// stored grant without the refresh and access tokens (ask signin.token).
type SignInGrant struct {
	Site             string        `json:"site"`
	Issuer           string        `json:"issuer"`
	RefreshExpiresAt *time.Time    `json:"refreshExpiresAt,omitempty"`
	Scope            string        `json:"scope,omitempty"`
	Person           *SignInPerson `json:"person,omitempty"`
	LaptopName       string        `json:"laptopName,omitempty"`
	// AllClubs: the person chose "All my clubs" (clubs made later come in).
	AllClubs *bool        `json:"allClubs,omitempty"`
	Clubs    []SignInClub `json:"clubs"`
	// Revoked is the clubs that refused this laptop, with the site's message,
	// by address.
	Revoked map[string]string `json:"revoked,omitempty"`
	// SignInAgain is set when the site no longer accepts the sign-in.
	SignInAgain string    `json:"signInAgain,omitempty"`
	SignedInAt  time.Time `json:"signedInAt"`
	UpdatedAt   time.Time `json:"updatedAt"`
}

// SignInClub is one club of a sign-in; Resource is its address (what
// signin.token takes).
type SignInClub struct {
	ID         string `json:"id,omitempty"`
	Name       string `json:"name"`
	National   bool   `json:"national,omitempty"`
	Resource   string `json:"resource"`
	BaseURL    string `json:"baseUrl,omitempty"`
	Slug       string `json:"slug,omitempty"`
	Role       string `json:"role,omitempty"`
	CanPublish bool   `json:"canPublish"`
}

// SignInPerson is who signed in.
type SignInPerson struct {
	ID       string `json:"id,omitempty"`
	Name     string `json:"name"`
	Callsign string `json:"callsign,omitempty"`
}

// SignInTokenParams is signin.token: a club's access token ("" resource = the
// sign-in's first club). Invalidate is a token the club just refused (401
// invalid_token): the host forgets it and asks the site for a fresh one.
type SignInTokenParams struct {
	Site       string `json:"site"`
	Resource   string `json:"resource,omitempty"`
	Invalidate string `json:"invalidate,omitempty"`
}

// SignInToken answers signin.token.
type SignInToken struct {
	Token     string     `json:"token"`
	ExpiresAt *time.Time `json:"expiresAt,omitempty"`
}

// SignInClubParams is signin.markRevoked (Message: the site's own words) and
// signin.clearRevoked.
type SignInClubParams struct {
	Site     string `json:"site"`
	Resource string `json:"resource"`
	Message  string `json:"message,omitempty"`
}

// SignInPersonParams is signin.setPerson.
type SignInPersonParams struct {
	Site   string       `json:"site"`
	Person SignInPerson `json:"person"`
}

// SignInRefusal is the data of a signin.* error with CodeInvalidState: the
// site refused (its OAuth error code, e.g. invalid_target,
// permission_revoked, two_factor_required, and its message).
type SignInRefusal struct {
	Error   string `json:"error"`
	Message string `json:"message,omitempty"`
}

// ---- 1.2: club history sources -------------------------------------------------

// Club history sources (contributes.historySources): the app's club history
// (past race days at the clubs this laptop is connected to, their results
// kept here to read offline) lists the plugin's site next to
// fpv-race-pits.com. The host asks when someone looks; the results the person
// keeps are the app's, and stay when the plugin goes.

// HistoryClubsParams is history.clubs: the clubs this laptop can read there.
type HistoryClubsParams struct {
	Source string  `json:"source"`
	Caller *Caller `json:"_caller,omitempty"`
}

// HistoryPastParams is history.past: a club's race days that are over,
// newest first, from Offset (a page at a time).
type HistoryPastParams struct {
	Source  string  `json:"source"`
	ClubKey string  `json:"clubKey"`
	Offset  int     `json:"offset"`
	Caller  *Caller `json:"_caller,omitempty"`
}

// HistoryResultsParams is history.results: one race day's results.
type HistoryResultsParams struct {
	Source  string  `json:"source"`
	ClubKey string  `json:"clubKey"`
	EventID string  `json:"eventId"`
	Caller  *Caller `json:"_caller,omitempty"`
}

// HistoryClub is one club the site lets this laptop read.
type HistoryClub struct {
	Key     string `json:"key"` // the site's stable key for it
	Name    string `json:"name"`
	Address string `json:"address,omitempty"` // the club's website
	Live    bool   `json:"live,omitempty"`    // the club this laptop publishes to there
}

// HistoryPast answers history.past (More: there are older ones).
type HistoryPast struct {
	Events []HistoryPastEvent `json:"events"`
	More   bool               `json:"more"`
}

// HistoryPastEvent is one race day that is over.
type HistoryPastEvent struct {
	ID       string     `json:"id"` // the site's id for it
	Title    string     `json:"title"`
	Date     string     `json:"date"`              // YYYY-MM-DD (first day)
	EndDate  string     `json:"endDate,omitempty"` // YYYY-MM-DD (last day)
	StartsAt *time.Time `json:"startsAt,omitempty"`
	Classes  []string   `json:"classes"`
	Heats    int        `json:"heats"`
	Pilots   int        `json:"pilots"`
	// Results: the site has results for it (else there is nothing to keep).
	Results bool   `json:"results"`
	URL     string `json:"url,omitempty"`
}

// HistoryResults answers history.results.
type HistoryResults struct {
	ClubName  string            `json:"clubName"`
	Address   string            `json:"address,omitempty"`
	Event     HistoryPastEvent  `json:"event"`
	Pilots    []HistoryPilot    `json:"pilots"`
	Standings []HistoryStanding `json:"standings"`
	Rounds    []HistoryRound    `json:"rounds"`
}

// HistoryPilot is one pilot in a race day's results.
type HistoryPilot struct {
	ID       string `json:"id"` // the site's id (rows and entries refer to it)
	Callsign string `json:"callsign"`
	Name     string `json:"name,omitempty"`
	Country  string `json:"country,omitempty"`
	PhotoURL string `json:"photoUrl,omitempty"`
	// LocalPilotID is this laptop's pilot of that person, matched by the
	// site's own pilot id, never by name ("" = none).
	LocalPilotID string `json:"localPilotId,omitempty"`
}

// HistoryStanding is one class's (or bracket's) final places.
type HistoryStanding struct {
	Class  string       `json:"class"`
	Group  string       `json:"group,omitempty"`  // a bracket or championship
	Status string       `json:"status,omitempty"` // provisional | final
	Rows   []HistoryRow `json:"rows"`
}

// HistoryRow is one pilot's place.
type HistoryRow struct {
	PilotID    string   `json:"pilotId"`
	Position   int      `json:"position"` // 0 = no place
	Laps       int      `json:"laps"`
	BestLapMs  int64    `json:"bestLapMs,omitempty"`
	Best3Ms    int64    `json:"best3Ms,omitempty"`
	TotalMs    int64    `json:"totalMs,omitempty"`
	Heats      int      `json:"heats,omitempty"`
	FastestLap bool     `json:"fastestLap,omitempty"`
	Points     *float64 `json:"points,omitempty"`
	DNF        bool     `json:"dnf,omitempty"`
	DNS        bool     `json:"dns,omitempty"`
	Qual       string   `json:"qual,omitempty"`
}

// HistoryRound is one round with its heats (for sites that keep heats).
type HistoryRound struct {
	Name  string        `json:"name"`
	Class string        `json:"class,omitempty"`
	Heats []HistoryHeat `json:"heats"`
}

// HistoryHeat is one heat and how each pilot did.
type HistoryHeat struct {
	Number     int            `json:"number"`
	Bracket    string         `json:"bracket,omitempty"`
	Status     string         `json:"status,omitempty"`
	StartedAt  *time.Time     `json:"startedAt,omitempty"`
	TargetLaps int            `json:"targetLaps,omitempty"`
	Entries    []HistoryEntry `json:"entries"`
}

// HistoryEntry is one pilot in a heat.
type HistoryEntry struct {
	PilotID   string  `json:"pilotId"`
	Channel   string  `json:"channel,omitempty"`
	Position  int     `json:"position"`
	Points    int     `json:"points,omitempty"`
	Laps      int     `json:"laps"`
	TotalMs   int64   `json:"totalMs,omitempty"`
	BestLapMs int64   `json:"bestLapMs,omitempty"`
	LapTimes  []int64 `json:"lapTimes"`
}

// ---- 1.2: pronunciation sites ------------------------------------------------

// Pronunciation sites (contributes.pronunciationSites): the laptop keeps a
// pilot's name pronunciation the same here, on fpv-race-pits.com and on the
// plugin's site. Newest wins; on the same time the pilot's own edit beats an
// official's. A change made anywhere is pushed to the other sites
// (pronounce.push); the plugin brings in its site's (pronounce.fromSite).
// Only the text: a pilot's own recording is never uploaded or removed.

// Who changed a pronunciation (PronounceChange.UpdatedBy).
const (
	PronounceByPilot    = "pilot"
	PronounceByOfficial = "official"
)

// PronounceChange is a pronunciation as one place has it.
type PronounceChange struct {
	Text      string    `json:"text"` // phonetic, e.g. "ROE-tor roo-OH-koh"
	AudioURL  string    `json:"audioUrl,omitempty"`
	UpdatedAt time.Time `json:"updatedAt"`
	UpdatedBy string    `json:"updatedBy"` // pilot | official
	ByName    string    `json:"byName,omitempty"`
	// From is where it came from: "app" (changed on this laptop) or a site's
	// id. The host sets it on what the plugin sends in.
	From string `json:"from,omitempty"`
}

// PronouncePushParams is pronounce.push. PilotID is this laptop's pilot.
type PronouncePushParams struct {
	Site    string          `json:"site"`
	PilotID string          `json:"pilotId"`
	Change  PronounceChange `json:"change"`
}

// PronouncePushResult answers pronounce.push: Applied, or Now — what the
// site holds when it kept a newer one (the app adopts it). Answer the error
// CodeNotFound when the pilot isn't on the site (nothing to tell it); any
// other error (the site can't be reached) keeps the change waiting.
type PronouncePushResult struct {
	Applied bool             `json:"applied"`
	Now     *PronounceChange `json:"now,omitempty"`
}

// PronounceFromSiteParams is pronounce.fromSite: the site's pronunciation of
// one of this laptop's pilots (a refresh of the club's members).
type PronounceFromSiteParams struct {
	Site    string          `json:"site"`
	PilotID string          `json:"pilotId"`
	Change  PronounceChange `json:"change"`
}

// PronounceFromSiteResult says whether it was taken (it won).
type PronounceFromSiteResult struct {
	Applied bool `json:"applied"`
}

// PronounceFlushParams is pronounce.flush: tell the sites what waited for
// one pilot ("" = every pilot), e.g. after the plugin's site was offline.
type PronounceFlushParams struct {
	PilotID string `json:"pilotId,omitempty"`
}
