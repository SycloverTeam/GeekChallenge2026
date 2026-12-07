package com.ctf.springpathwhitebox.controller; 

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AdminController {

    
    @Value("${FLAG:flag-test}")
    private String flag;

    @GetMapping("/admin/flag")
    public String getFlag() {
        
        if (!flag.startsWith("SYC{")) {
            return "SYC{" + flag + "}";
        }
        return flag;
    }
    
    @GetMapping("/")
    public String index() {
        return "Welcome to the system. flag is provided.";
    }
}