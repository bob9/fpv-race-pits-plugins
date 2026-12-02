package fpvracepits

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"

	"github.com/bob9/fpv-race-pits-plugins/sdk/go/protocol"
	"github.com/bob9/fpv-race-pits-plugins/sdk/go/rpc"
)

// Sign-in sites (protocol 1.2, contributes.signInSites): the app signs the
// laptop in to a site the plugin declares ("Sign in with …" on its sign-in
// screen) and keeps the sign-in; the plugin answers where the site is
// (OnSignInDescribe), follows changes (OnSignInChanged) and asks for a club's
// access token when it calls that club (SignInToken, or SignInTransport on an
// http.Client).

// Re-exported sign-in types.
type (
	SignInDescription = protocol.SignInDescription
	SignInAbout       = protocol.SignInAbout
	SignInAboutPoint  = protocol.SignInAboutPoint
	SignInChanged     = protocol.SignInChanged
	SignInGrant       = protocol.SignInGrant
	SignInClub        = protocol.SignInClub
	SignInPerson      = protocol.SignInPerson
)

// ErrSignedOut: this laptop isn't signed in to the site. The person signs in
// on the app's sign-in screen; keep what waits to be sent.
var ErrSignedOut = errors.New("fpvracepits: not signed in")

// ErrSignInAgain: the site no longer accepts the laptop's sign-in (signed
// out on the website, revoked, or unused too long). The person signs in
// again; nothing waiting is lost.
var ErrSignInAgain = errors.New("fpvracepits: sign in again")

// signInErr wraps the host's sign-in answers so errors.Is finds
// ErrSignedOut and ErrSignInAgain (the *rpc.Error stays reachable too).
func signInErr(err error) error {
	switch rpc.ErrorCode(err) {
	case rpc.CodeSignedOut:
		return fmt.Errorf("%w: %w", ErrSignedOut, err)
	case rpc.CodeSignInAgain:
		return fmt.Errorf("%w: %w", ErrSignInAgain, err)
	}
	return err
}

// SignInRefused reports a site's refusal of a club (signin.token,
// signin.refreshClubs): its OAuth error code (invalid_target,
// permission_revoked, two_factor_required …) and message.
func SignInRefused(err error) (code, message string, ok bool) {
	var e *rpc.Error
	if !errors.As(err, &e) || e.Code != rpc.CodeInvalidState || len(e.Data) == 0 {
		return "", "", false
	}
	var r protocol.SignInRefusal
	if json.Unmarshal(e.Data, &r) != nil || r.Error == "" {
		return "", "", false
	}
	return r.Error, r.Message, true
}

// OnSignInDescribe answers signin.describe: where one of the plugin's sites
// is (Base), what to ask for (Scope) and what the sign-in screen says (About,
// in lang). Answer within 3 seconds; the app keeps an answer for a minute.
func (p *Plugin) OnSignInDescribe(fn func(ctx context.Context, site, lang string) (SignInDescription, error)) {
	p.Handle(protocol.MethodSignInDescribe, func(ctx context.Context, params json.RawMessage) (any, error) {
		var q protocol.SignInDescribeParams
		if err := json.Unmarshal(params, &q); err != nil {
			return nil, rpc.Errorf(rpc.CodeInvalidParams, "signin.describe: %v", err)
		}
		return fn(ctx, q.Site, q.Lang)
	})
}

// OnSignInChanged follows the sign-in (signin.changed): Kind is signedIn,
// signedOut or changed (clubs, a refusal, sign in again). Notifications come
// one at a time: do slow work (a call to the site) in a goroutine.
func (p *Plugin) OnSignInChanged(fn func(ctx context.Context, ch SignInChanged)) {
	p.Handle(protocol.MethodSignInChanged, func(ctx context.Context, params json.RawMessage) (any, error) {
		var ch SignInChanged
		if err := json.Unmarshal(params, &ch); err == nil {
			fn(ctx, ch)
		}
		return nil, nil
	})
}

// SignInGrant is the site's sign-in on this laptop (nil: signed out).
func (p *Plugin) SignInGrant(ctx context.Context, site string) (*SignInGrant, error) {
	var g *SignInGrant
	if err := p.Call(ctx, protocol.MethodSignInGrant, protocol.SignInSiteParams{Site: site}, &g); err != nil {
		return nil, signInErr(err)
	}
	return g, nil
}

// SignInToken is a club's current access token (resource: the club's
// address; "" = the sign-in's first club). invalidate is a token the club
// just refused (401): the app forgets it and gets a fresh one.
func (p *Plugin) SignInToken(ctx context.Context, site, resource, invalidate string) (string, error) {
	var t protocol.SignInToken
	err := p.Call(ctx, protocol.MethodSignInToken, protocol.SignInTokenParams{Site: site, Resource: resource, Invalidate: invalidate}, &t)
	if err != nil {
		return "", signInErr(err)
	}
	return t.Token, nil
}

// SignInRefreshClubs asks the site for the sign-in's clubs again now (a club
// just made on the website).
func (p *Plugin) SignInRefreshClubs(ctx context.Context, site string) error {
	return signInErr(p.Call(ctx, protocol.MethodSignInRefreshClubs, protocol.SignInSiteParams{Site: site}, nil))
}

// SignInMarkRevoked records that a club refused this laptop
// (permission_revoked, with the site's own message); the sign-in screen says
// so until the person signs in again.
func (p *Plugin) SignInMarkRevoked(ctx context.Context, site, resource, message string) error {
	return signInErr(p.Call(ctx, protocol.MethodSignInMarkRevoked, protocol.SignInClubParams{Site: site, Resource: resource, Message: message}, nil))
}

// SignInClearRevoked forgets a club's refusal (it accepted a request again).
func (p *Plugin) SignInClearRevoked(ctx context.Context, site, resource string) error {
	return signInErr(p.Call(ctx, protocol.MethodSignInClearRevoked, protocol.SignInClubParams{Site: site, Resource: resource}, nil))
}

// SignInSetPerson records who signed in, for a site whose token answer
// doesn't say (ask the site's whoami).
func (p *Plugin) SignInSetPerson(ctx context.Context, site string, person SignInPerson) error {
	return signInErr(p.Call(ctx, protocol.MethodSignInSetPerson, protocol.SignInPersonParams{Site: site, Person: person}, nil))
}

// SignInSignOut signs this laptop out of the site (as the sign-in screen's
// Sign out does: the site is told, the sign-in is forgotten).
func (p *Plugin) SignInSignOut(ctx context.Context, site string) error {
	return signInErr(p.Call(ctx, protocol.MethodSignInSignOut, protocol.SignInSiteParams{Site: site}, nil))
}

// SignInTransport puts a signed-in club's access token on requests to that
// club's own address (requests to any other host — a picture on a file
// server — go out as they are). When the club answers 401 (the token is
// unknown or expired there) or 400 choose_club, it asks the app for a fresh
// token once and sends the request again; a 403 permission_revoked or
// two_factor_required is recorded against the club (SignInMarkRevoked). The
// response is returned as it came, so the caller still sees a refusal.
//
//	hc := &http.Client{Transport: p.SignInTransport("aufpv", club.Resource, nil)}
type SignInTransport struct {
	Plugin   *Plugin
	Site     string
	Resource string // the club's address
	Base     http.RoundTripper
}

// SignInTransport is a SignInTransport for one club (base nil: http.DefaultTransport).
func (p *Plugin) SignInTransport(site, resource string, base http.RoundTripper) *SignInTransport {
	return &SignInTransport{Plugin: p, Site: site, Resource: resource, Base: base}
}

func (t *SignInTransport) base() http.RoundTripper {
	if t.Base != nil {
		return t.Base
	}
	return http.DefaultTransport
}

func (t *SignInTransport) wants(r *http.Request) bool {
	u, err := url.Parse(t.Resource)
	return err == nil && u.Host != "" && strings.EqualFold(u.Host, r.URL.Host)
}

// RoundTrip implements http.RoundTripper.
func (t *SignInTransport) RoundTrip(r *http.Request) (*http.Response, error) {
	if t.Plugin == nil || !t.wants(r) {
		return t.base().RoundTrip(r)
	}
	ctx := r.Context()
	tok, err := t.Plugin.SignInToken(ctx, t.Site, t.Resource, "")
	if err != nil {
		if r.Body != nil {
			_ = r.Body.Close()
		}
		return nil, err
	}
	resp, err := t.base().RoundTrip(withBearer(r, tok))
	if err != nil {
		return nil, err
	}
	retry := resp.StatusCode == http.StatusUnauthorized
	if resp.StatusCode == http.StatusBadRequest || resp.StatusCode == http.StatusForbidden {
		b, _ := io.ReadAll(io.LimitReader(resp.Body, 64<<10))
		_ = resp.Body.Close()
		resp.Body = io.NopCloser(bytes.NewReader(b))
		code, msg := refusalOf(b)
		switch {
		case resp.StatusCode == http.StatusBadRequest && code == "choose_club":
			retry = true // a token for no club: ask for this club's
		case resp.StatusCode == http.StatusForbidden && code == "permission_revoked":
			_ = t.Plugin.SignInMarkRevoked(ctx, t.Site, t.Resource, msg)
		case resp.StatusCode == http.StatusForbidden && code == "two_factor_required":
			if msg == "" {
				msg = "Your club needs two-step sign-in for officials — turn it on in your account on the website, then sign in again."
			}
			_ = t.Plugin.SignInMarkRevoked(ctx, t.Site, t.Resource, msg)
		}
	}
	if !retry || (r.Body != nil && r.GetBody == nil) {
		return resp, nil // nothing to retry, or a body that can't be sent twice
	}
	tok2, err := t.Plugin.SignInToken(ctx, t.Site, t.Resource, tok)
	if err != nil || tok2 == tok {
		return resp, nil
	}
	r2 := withBearer(r, tok2)
	if r.GetBody != nil {
		body, err := r.GetBody()
		if err != nil {
			return resp, nil
		}
		r2.Body = body
	}
	_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 64<<10))
	_ = resp.Body.Close()
	return t.base().RoundTrip(r2)
}

func withBearer(r *http.Request, tok string) *http.Request {
	r2 := r.Clone(r.Context())
	r2.Header.Set("Authorization", "Bearer "+tok)
	return r2
}

// refusalOf reads a site's error body: OAuth's {"error"} or the sync API's
// {"code"}, with its message.
func refusalOf(body []byte) (code, message string) {
	var w struct {
		Error       string `json:"error"`
		Code        string `json:"code"`
		Message     string `json:"message"`
		Description string `json:"error_description"`
	}
	if json.Unmarshal(bytes.TrimSpace(body), &w) != nil {
		return "", ""
	}
	code = w.Code
	if code == "" {
		code = w.Error
	}
	message = w.Message
	if message == "" {
		message = w.Description
	}
	return code, message
}
