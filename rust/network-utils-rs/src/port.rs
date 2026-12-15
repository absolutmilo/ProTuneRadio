//! The Rust port of `network_utils.py`.
//!
//! Replace each `unimplemented!` with the port of the source function. Return `Err` where
//! the source throws or raises: the caller gets an error there too. After changing a
//! signature, run `rust-anything refresh` to regenerate the bindings. `rust-anything diff` checks
//! behavior against what the source recorded.

#![forbid(unsafe_code)]

use std::net::{IpAddr, ToSocketAddrs};

use ipnet::IpNet;
use serde_json::Value;
use url::{Host, Url};

const BAD_INPUT: &str = "ValueError: URL vacía o demasiado larga";
const INVALID_CHARS: &str = "ValueError: La URL contiene caracteres no válidos";
const INVALID_URL: &str = "ValueError: URL no válida";
const HTTP_ONLY: &str = "ValueError: Solo se permiten URLs HTTP o HTTPS";
const INVALID_HOST: &str =
    "ValueError: La URL debe incluir un host válido y no puede incluir credenciales";
const LOCAL_HOST: &str = "ValueError: No se permiten hosts locales";
const DNS_ERROR: &str = "ValueError: No se pudo resolver el host de la URL";
const NON_PUBLIC: &str = "ValueError: La URL debe apuntar a una dirección pública";

fn scheme_end(url: &str) -> Option<usize> {
    let colon = url.find(':')?;
    let scheme = &url[..colon];
    let mut chars = scheme.chars();
    if !chars.next()?.is_ascii_alphabetic()
        || !chars.all(|c| c.is_ascii_alphanumeric() || matches!(c, '+' | '-' | '.'))
    {
        return None;
    }
    Some(colon)
}

fn has_nonempty_authority(url: &str, scheme_end: usize) -> bool {
    url[scheme_end + 1..]
        .strip_prefix("//")
        .and_then(|rest| rest.split(['/', '?', '#']).next())
        .is_some_and(|authority| !authority.is_empty())
}

const NON_GLOBAL_NETWORKS: &[&str] = &[
    "0.0.0.0/8",
    "10.0.0.0/8",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.0.0.0/29",
    "192.0.0.170/31",
    "192.0.2.0/24",
    "192.168.0.0/16",
    "198.18.0.0/15",
    "198.51.100.0/24",
    "203.0.113.0/24",
    "240.0.0.0/4",
    "255.255.255.255/32",
    "100.64.0.0/10",
    "::1/128",
    "::/128",
    "::ffff:0:0/96",
    "100::/64",
    "2001::/23",
    "2001:2::/48",
    "2001:db8::/32",
    "2001:10::/28",
    "fc00::/7",
    "fe80::/10",
];

fn is_global(address: IpAddr) -> bool {
    !NON_GLOBAL_NETWORKS.iter().any(|network| {
        network
            .parse::<IpNet>()
            .is_ok_and(|network| network.contains(&address))
    })
}

/// Port of `validate_http_url` (`network_utils.py:7`).
pub fn validate_http_url(url: serde_json::Value) -> Result<serde_json::Value, String> {
    let Value::String(url) = url else {
        return Err(BAD_INPUT.into());
    };
    if url.is_empty() || url.chars().count() > 2048 {
        return Err(BAD_INPUT.into());
    }
    if url.chars().any(|c| (c as u32) < 32 || c.is_whitespace()) {
        return Err(INVALID_CHARS.into());
    }

    let Some(scheme_end) = scheme_end(&url) else {
        return Err(HTTP_ONLY.into());
    };
    let scheme = url[..scheme_end].to_ascii_lowercase();
    let has_authority = has_nonempty_authority(&url, scheme_end);

    if has_authority {
        Url::parse(&url).map_err(|_| INVALID_URL.to_string())?;
    }
    if scheme != "http" && scheme != "https" {
        return Err(HTTP_ONLY.into());
    }
    if !has_authority {
        return Err(INVALID_HOST.into());
    }

    let parsed = Url::parse(&url).map_err(|_| INVALID_URL.to_string())?;
    if !parsed.username().is_empty() || parsed.password().is_some() {
        return Err(INVALID_HOST.into());
    }

    let host = parsed.host().ok_or_else(|| INVALID_HOST.to_string())?;
    let hostname = match host {
        Host::Domain(hostname) => hostname.trim_end_matches('.').to_ascii_lowercase(),
        Host::Ipv4(address) => address.to_string(),
        Host::Ipv6(address) => address.to_string(),
    };
    if hostname.is_empty() {
        return Err(INVALID_HOST.into());
    }
    if hostname == "localhost" || hostname.ends_with(".localhost") || hostname.ends_with(".local") {
        return Err(LOCAL_HOST.into());
    }

    if let Ok(address) = hostname.parse::<IpAddr>() {
        return if is_global(address) {
            Ok(Value::String(url))
        } else {
            Err(NON_PUBLIC.into())
        };
    }

    let port = parsed
        .port()
        .filter(|port| *port != 0)
        .unwrap_or(if scheme == "https" { 443 } else { 80 });
    let addresses = (hostname.as_str(), port)
        .to_socket_addrs()
        .map_err(|_| DNS_ERROR.to_string())?;
    let mut found_address = false;
    for resolved in addresses {
        found_address = true;
        if !is_global(resolved.ip()) {
            return Err(NON_PUBLIC.into());
        }
    }
    if !found_address {
        return Err(NON_PUBLIC.into());
    }

    Ok(Value::String(url))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn validate(url: &str) -> Result<Value, String> {
        validate_http_url(Value::String(url.to_string()))
    }

    #[test]
    fn accepts_global_ip_addresses_and_returns_the_original_url() {
        for url in [
            "https://93.184.216.34:0/stream",
            "http://192.0.0.8/",
            "http://224.0.0.1/",
        ] {
            assert_eq!(validate(url), Ok(Value::String(url.to_string())));
        }
    }

    #[test]
    fn rejects_non_global_ip_addresses() {
        for address in [
            "0.1.2.3",
            "10.0.0.5",
            "100.64.0.1",
            "127.0.0.1",
            "169.254.1.2",
            "172.16.0.1",
            "192.0.0.1",
            "192.0.2.1",
            "192.168.1.1",
            "198.18.0.1",
            "198.51.100.1",
            "203.0.113.1",
            "240.0.0.1",
            "255.255.255.255",
            "[::1]",
            "[::ffff:8.8.8.8]",
            "[2001:db8::1]",
            "[fc00::1]",
            "[fe80::1]",
        ] {
            let url = format!("http://{address}/");
            assert_eq!(validate(&url), Err(NON_PUBLIC.to_string()), "{address}");
        }
    }

    #[test]
    fn rejects_invalid_schemes_credentials_and_whitespace() {
        for (url, expected) in [
            ("ftp://93.184.216.34/", HTTP_ONLY),
            ("file:///etc/passwd", HTTP_ONLY),
            ("http://user:password@93.184.216.34/", INVALID_HOST),
            ("http://localhost/", LOCAL_HOST),
            ("http://93.184.216.34/a b", INVALID_CHARS),
        ] {
            assert_eq!(validate(url), Err(expected.to_string()), "{url}");
        }
    }

    #[test]
    fn rejects_non_string_and_oversized_values() {
        assert_eq!(validate_http_url(Value::Null), Err(BAD_INPUT.to_string()));
        assert_eq!(
            validate(&format!("http://93.184.216.34/{}", "a".repeat(2048))),
            Err(BAD_INPUT.to_string())
        );
    }
}
