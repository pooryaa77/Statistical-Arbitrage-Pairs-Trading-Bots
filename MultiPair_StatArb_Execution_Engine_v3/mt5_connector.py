# mt5_connector.py
"""
MT5 Connection Manager for Statistical Arbitrage Bot
Handles initialization, authentication, and symbol validation
"""

import os
import time
import subprocess
import platform
from typing import Optional, List
import MetaTrader5 as mt5
import multiprocessing


class MT5Connector:
    """Manages MT5 terminal connection with retry logic and fallback"""
    
    def __init__(self):
        """Initialize connector with hardcoded configuration"""
        # ============ HARDCODED CONFIGURATION ============
        self.mt5_path = r"C:\Alpari MT5_A\terminal64.exe"
        self.mt5_login = int(os.getenv("MT5_LOGIN", "0"))  # Your account number
        self.mt5_password = os.getenv("MT5_PASSWORD", "")
        self.mt5_server = "Alpari-MT5-Demo"  # Or your broker server name
        # =================================================
        
        self.connection_attempts = 4
        self.retry_delay_sec = 2.5
        self.allow_fallback = True
        self.portable_mode = True
        
        self.connected = False
        self.account_info = None
        
    def _path_exists(self, path: str) -> bool:
        """Safely check if path exists"""
        try:
            return bool(path) and os.path.exists(path)
        except Exception:
            return False
    
    def _auto_start_terminal(self) -> None:
        """Attempt to start MT5 terminal if not running"""
        if not self.mt5_path or not self._path_exists(self.mt5_path):
            return
        
        try:
            args = [self.mt5_path]
            if self.portable_mode:
                args.append("/portable")
            
            subprocess.Popen(
                args,
                close_fds=(platform.system() != "Windows")
            )
            print(f"[MT5Connector] Started MT5 terminal: {self.mt5_path}")
            time.sleep(1.5)
        except Exception as e:
            print(f"[MT5Connector] Could not auto-start terminal: {e}")
    
    def _attempt_initialize(self, use_path: bool) -> tuple[bool, Optional[tuple]]:
        """Single initialization attempt"""
        kwargs = {}
        
        if use_path and self.mt5_path:
            kwargs["path"] = self.mt5_path
        
        if self.mt5_login:
            kwargs["login"] = int(self.mt5_login)
        
        if self.mt5_password:
            kwargs["password"] = self.mt5_password
        
        if self.mt5_server:
            kwargs["server"] = self.mt5_server
        
        success = mt5.initialize(**kwargs)
        error = None if success else mt5.last_error()
        
        return success, error
    
    def connect(self, required_symbols: Optional[List[str]] = None) -> bool:
        """
        Establish connection to MT5 terminal
        
        Args:
            required_symbols: List of symbols to validate and enable
            
        Returns:
            True if connection successful
            
        Raises:
            RuntimeError: If connection fails after all retries
        """
        # Validate path if provided
        if self.mt5_path and not self._path_exists(self.mt5_path):
            raise RuntimeError(f"MT5 path does not exist: {self.mt5_path}")
        
        # Auto-start terminal
        self._auto_start_terminal()
        
        last_error = None
        
        # Primary connection attempts (with path)
        if self.mt5_path:
            for attempt in range(1, self.connection_attempts + 1):
                success, error = self._attempt_initialize(use_path=True)
                
                if success:
                    self.account_info = mt5.account_info()
                    if self.account_info:
                        print(f"[MT5Connector] Connected: login={self.account_info.login} "
                              f"server={self.account_info.server} balance={self.account_info.balance}")
                    else:
                        print(f"[MT5Connector] Connected (no account info available)")
                    
                    self.connected = True
                    self._validate_symbols(required_symbols)
                    return True
                
                last_error = error
                print(f"[MT5Connector] Attempt {attempt}/{self.connection_attempts} failed: {error}")
                
                try:
                    mt5.shutdown()
                except Exception:
                    pass
                
                if attempt < self.connection_attempts:
                    time.sleep(self.retry_delay_sec)
        
        # Fallback: attach to any running terminal
        if self.allow_fallback:
            print("[MT5Connector] Trying fallback connection (no path)...")
            
            for attempt in range(1, 3):
                success, error = self._attempt_initialize(use_path=False)
                
                if success:
                    self.account_info = mt5.account_info()
                    if self.account_info:
                        print(f"[MT5Connector] Fallback connected: login={self.account_info.login}")
                    else:
                        print(f"[MT5Connector] Fallback connected (active terminal)")
                    
                    self.connected = True
                    self._validate_symbols(required_symbols)
                    return True
                
                last_error = error
                print(f"[MT5Connector] Fallback attempt {attempt}/2 failed: {error}")
                
                try:
                    mt5.shutdown()
                except Exception:
                    pass
                
                time.sleep(self.retry_delay_sec)
        
        raise RuntimeError(f"MT5 connection failed after all retries. Last error: {last_error}")
    
    def _validate_symbols(self, symbols: Optional[List[str]]) -> None:
        """Ensure required symbols are visible in Market Watch"""
        if not symbols:
            return
        
        for symbol in symbols:
            sym_info = mt5.symbol_info(symbol)
            
            if sym_info is None:
                print(f"[MT5Connector] Warning: Symbol {symbol} not found")
                continue
            
            if not sym_info.visible:
                if mt5.symbol_select(symbol, True):
                    print(f"[MT5Connector] Enabled symbol: {symbol}")
                else:
                    print(f"[MT5Connector] Warning: Could not enable {symbol}")
    
    def disconnect(self) -> None:
        """Safely shutdown MT5 connection"""
        if self.connected:
            try:
                mt5.shutdown()
                print("[MT5Connector] Disconnected from MT5")
            except Exception as e:
                print(f"[MT5Connector] Shutdown error: {e}")
            finally:
                self.connected = False
                self.account_info = None
    
    def get_account_info(self) -> Optional[object]:
        """Get current account information"""
        if not self.connected:
            return None
        return mt5.account_info()
    
    def is_connected(self) -> bool:
        """Check if connection is active"""
        return self.connected and mt5.terminal_info() is not None


# Convenience function for simple usage
def connect_mt5(symbols: Optional[List[str]] = None) -> MT5Connector:
    """
    Quick connection helper
    
    Args:
        symbols: List of required symbols
        
    Returns:
        Connected MT5Connector instance
    """
    connector = MT5Connector()
    connector.connect(required_symbols=symbols)
    return connector
