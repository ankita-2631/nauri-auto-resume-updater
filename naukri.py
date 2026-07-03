"""Selenium automation for keeping a Naukri.com profile fresh.

Two actions are performed on each run:
  1. Re-upload the resume (updates the "last updated" timestamp).
  2. Toggle the resume headline and restore it (a second freshness signal that
     needs no OTP and leaves the headline unchanged for recruiters).

Naukri periodically changes their DOM, so selectors use several fallbacks and
every step is logged. If Naukri changes their markup, update the XPATH/CSS
constants below.
"""
from __future__ import annotations

import logging
import time

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from config import Config

logger = logging.getLogger("naukri")

LOGIN_URL = "https://www.naukri.com/nlogin/login"
PROFILE_URL = "https://www.naukri.com/mnjuser/profile"

# Login page selectors
EMAIL_INPUTS = [(By.ID, "usernameField"), (By.CSS_SELECTOR, "input[type='text']")]
PASSWORD_INPUTS = [(By.ID, "passwordField"), (By.CSS_SELECTOR, "input[type='password']")]
LOGIN_BUTTONS = [
    (By.XPATH, "//button[@type='submit' and contains(., 'Login')]"),
    (By.XPATH, "//button[@type='submit']"),
]

# Resume upload selectors
RESUME_INPUTS = [(By.ID, "attachCV"), (By.CSS_SELECTOR, "input[type='file']")]


def _build_driver(headless: bool) -> webdriver.Chrome:
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1366,900")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(60)
    return driver


def _dump_inputs(driver) -> None:
    """Log all input fields on the current page to help refine selectors."""
    try:
        inputs = driver.find_elements(By.TAG_NAME, "input")
        logger.info("Found %d input fields on the current view:", len(inputs))
        for i, el in enumerate(inputs):
            logger.info(
                "  input[%d]: id=%r name=%r type=%r placeholder=%r visible=%s",
                i,
                el.get_attribute("id"),
                el.get_attribute("name"),
                el.get_attribute("type"),
                el.get_attribute("placeholder"),
                el.is_displayed(),
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not dump inputs: %s", exc)


def _find_first(driver, locators, timeout: int = 20, require_visible: bool = True):
    """Return the first element matching any locator, waiting up to timeout.

    When require_visible is False, hidden elements (e.g. file inputs concealed
    behind styled buttons) are also accepted.
    """
    end = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < end:
        for by, value in locators:
            try:
                element = driver.find_element(by, value)
                if not require_visible or element.is_displayed():
                    return element
            except NoSuchElementException as exc:
                last_error = exc
        time.sleep(0.5)
    raise TimeoutException(f"None of the locators were found: {locators}") from last_error


def login(driver, cfg: Config) -> None:
    logger.info("Opening login page")
    driver.get(LOGIN_URL)

    email_field = _find_first(driver, EMAIL_INPUTS)
    email_field.clear()
    email_field.send_keys(cfg.email)

    password_field = _find_first(driver, PASSWORD_INPUTS)
    password_field.clear()
    password_field.send_keys(cfg.password)

    login_button = _find_first(driver, LOGIN_BUTTONS)
    login_button.click()

    # Wait until we are redirected away from the login page.
    WebDriverWait(driver, 40).until(lambda d: "nlogin/login" not in d.current_url)
    logger.info("Login successful")


def update_resume(driver, cfg: Config) -> None:
    logger.info("Navigating to profile page for resume update")
    driver.get(PROFILE_URL)
    time.sleep(3)

    file_input = _find_first(driver, RESUME_INPUTS, timeout=30, require_visible=False)
    # A file input can be present but hidden; sending keys still works.
    file_input.send_keys(cfg.resume_path)
    logger.info("Resume file submitted: %s", cfg.resume_path)

    # Give Naukri time to process the upload and show a success toast.
    time.sleep(8)
    logger.info("Resume update completed")


def _open_headline_editor(driver) -> None:
    """Open the 'Resume headline' editor on the profile page."""
    driver.get(PROFILE_URL)
    time.sleep(3)
    edit_locators = [
        (
            By.XPATH,
            "//*[contains(@class,'resumeHeadline')]//span[contains(@class,'edit')]",
        ),
        (
            By.XPATH,
            "//*[contains(translate(.,'RESUME','resume'),'resume headline')]"
            "/ancestor::*[self::div or self::section][1]//span[contains(@class,'edit')]",
        ),
        (
            By.XPATH,
            "//*[contains(translate(.,'RESUME','resume'),'resume headline')]"
            "/following::span[contains(@class,'edit')][1]",
        ),
    ]
    editor = _find_first(driver, edit_locators, timeout=20)
    try:
        editor.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", editor)
    time.sleep(2)


HEADLINE_FIELDS = [
    (By.ID, "resumeHeadlineTxt"),
    (By.CSS_SELECTOR, "textarea[name='resumeHeadline']"),
    (By.XPATH, "//textarea[contains(@id,'resumeHeadline') or contains(@name,'resumeHeadline')]"),
    (By.XPATH, "//textarea"),
]
SAVE_BUTTONS = [
    (By.XPATH, "//button[@type='submit' and (contains(.,'Save') or contains(.,'save'))]"),
    (By.XPATH, "//form//button[contains(.,'Save')]"),
    (By.XPATH, "//button[contains(.,'Save')]"),
]


def _get_headline_field(driver):
    try:
        return _find_first(driver, HEADLINE_FIELDS, timeout=15, require_visible=False)
    except TimeoutException:
        _dump_inputs(driver)
        raise


def _save_open_editor(driver) -> None:
    save_button = _find_first(driver, SAVE_BUTTONS, timeout=10)
    try:
        save_button.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", save_button)
    time.sleep(4)


def _set_headline(driver, text: str) -> None:
    field = _get_headline_field(driver)
    field.clear()
    field.send_keys(text)
    _save_open_editor(driver)


def update_headline(driver, cfg: Config) -> None:
    """Toggle the resume headline to register a profile edit, then restore it.

    Appends a trailing space, saves, then removes it and saves again. Recruiters
    see the identical headline afterward, but each save refreshes the profile's
    "last updated" timestamp.
    """
    logger.info("Refreshing resume headline")
    try:
        _open_headline_editor(driver)
        original = (_get_headline_field(driver).get_attribute("value") or "").rstrip()

        if not original:
            logger.warning("Resume headline is empty; skipping headline refresh.")
            return

        _set_headline(driver, original + " ")
        logger.info("Resume headline temporarily modified")

        _open_headline_editor(driver)
        _set_headline(driver, original)
        logger.info("Resume headline restored to original value")
    except (TimeoutException, NoSuchElementException) as exc:
        logger.warning(
            "Could not update resume headline (Naukri layout may have changed): %s", exc
        )


def run_update(cfg: Config) -> None:
    """Perform a single full freshness update run."""
    driver = None
    try:
        driver = _build_driver(cfg.headless)
        login(driver, cfg)
        update_resume(driver, cfg)
        update_headline(driver, cfg)
        logger.info("Profile freshness update finished successfully")
    except Exception:  # noqa: BLE001 - log full context, never crash the scheduler
        logger.exception("Profile update run failed")
        raise
    finally:
        if driver is not None:
            driver.quit()
