package com.example.shop;

import com.code_intelligence.jazzer.junit.FuzzTest;

class OrderImporterFuzzTest {

    @FuzzTest
    void importOrder(byte[] data) {
        try {
            new OrderImporter().importOrder(data);
        } catch (OrderImporter.ImportException expected) {
            // documented rejection; any other exception is a finding
        }
    }
}
