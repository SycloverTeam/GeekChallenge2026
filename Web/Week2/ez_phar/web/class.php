<?php
class Cache {
    public $driver;
    public function __destruct() {
        if ($this->driver) {
            $this->driver->save();
        }
    }
}

class FileDriver {
    public $path;
    public $data;
    public function save() {
        @file_put_contents($this->path, $this->data);
    }
}
